# ReTedAI ECS deployment

`ecs.yaml` defines the cluster and passes six sets of service inputs to
`ecs-service.yaml`. The shared template defines the task, discovery record, log
group, deployment settings, scalable target, and target-tracking policy once.
The parent passes explicit scaling values for every service so each service can
be tuned independently. To change the retention policy for all six services,
edit `RetentionInDays` in `ecs-service.yaml`. Use the images built from the
deploy branch. Build the web image with
`--build-arg NEXT_PUBLIC_KEYCLOAK_URL=https://<keycloak-host>` so the browser
uses the deployed Keycloak URL. Next.js embeds that public setting at build time.

The deployed scope contains six services because SCRUM-86 removed the former
Automation and RabbitMQ components. They must not be reintroduced by this stack.
Keycloak has a separate nested template, `ecs-keycloak.yaml`, so its startup,
health check, and single-instance deployment settings do not affect the six
application services.

## Keycloak service (SCRUM-85)

The parent stack adds Keycloak to the existing cluster, private application
subnets, task security group, and Cloud Map namespace as `keycloak.retedai.local`
(or the configured namespace). No ALB target or public IP is added. The existing
foundation already permits task-to-task traffic on 8080 and task-to-RDS traffic
on 5432. The management port 9000 is checked inside the container only.

Supply these additional parent inputs:

| Input | Value |
| --- | --- |
| KeycloakDatabaseSecretArn | `KeycloakDatabaseSecretArn` output of the SCRUM-71 RDS stack; JSON keys `url`, `username`, `password`. Its JDBC URL already requires PostgreSQL TLS. |
| KeycloakHostname | Public HTTPS origin, default `https://retedai.diwaspandit.com.np`; no trailing slash or realm path. |
| KeycloakImage | Required versioned production image built from `db/keycloak/production`; upstream Keycloak alone does not contain the production realm or startup checks. |
| ExistingKeycloakBootstrapAdminSecretArn | Leave blank on the first deployment; supply the retained bootstrap secret ARN when recreating the stack against an existing database. JSON keys: `username`, `password`. |
| ExistingKeycloakAnalystSecretArn, ExistingKeycloakApproverSecretArn, ExistingKeycloakAdminSecretArn | Optional retained application-user credential ARNs; leave blank to generate a separate secret for each account. |
| ExistingKeycloakCaseSyncSecretArn | Optional retained `retedai-case-sync` credential ARN with `clientId` and `secret` JSON keys; blank generates a new client secret. |

Run the existing `db/aws/init_rds.sh` before starting this service: the RDS
template supplies credentials but the script creates the `keycloak` database.
No new database or networking is provisioned. The execution role can read only
the database secret and the selected bootstrap-admin, application-user, and case-sync secrets. ECS injects their
JSON fields as environment variables on Fargate platform 1.4.0. Outputs expose
the bootstrap secret ARN, service name, and internal URL, never credentials.
The generated master-realm bootstrap account is separate from application users;
its password only creates the initial account and does not rotate an existing
administrator when the task restarts.

The production image runs `start --optimized --import-realm`, with PostgreSQL, strict public HTTPS hostname,
dynamic private backchannel, and `xforwarded` proxy headers. Internal HTTP is
enabled because TLS terminates at the existing ALB. The production Dockerfile
prebuilds PostgreSQL, health, and metrics support without any credentials.
Health and metrics are enabled so
`/health/ready` includes the database connection check. ECS probes it on loopback
port 9000 using Bash, without adding curl to the image, allowing 120 seconds for
startup. The task has 0.5 vCPU, 2 GiB RAM, a maximum of 20 database connections,
30-day logs, and 120 seconds for graceful shutdown.

Single-instance operation is deliberate: the scalable target has minimum and
maximum capacity one, without a hardcoded `DesiredCount` or a CPU scaling policy.
Rolling updates stop the old task first (`MinimumHealthyPercent: 0`,
`MaximumPercent: 100`), so login is briefly unavailable during replacement.
Production Infinispan caching stays enabled; the `kubernetes` transport stack
uses DNS_PING with Cloud Map A records instead of unsupported VPC multicast.
There is no multi-node cache network configuration. Do not increase the capacity
until cache transport, session behavior, and rolling updates are designed and
tested together. In-progress login flows may need to restart after replacement.

Deployed login verification remains later
SCRUM-85 work. In particular, this service definition alone does not make public
sign-in available. Keep the existing backend `KeycloakUrl` and `KeycloakIssuer`
inputs aligned when that integration is performed. Local Compose is unchanged.

References: [Keycloak 26.0 caching](https://github.com/keycloak/keycloak/blob/26.0.7/docs/guides/server/caching.adoc),
[reverse proxy settings](https://github.com/keycloak/keycloak/blob/26.0.7/docs/guides/server/reverseproxy.adoc),
and [database-aware health checks](https://github.com/keycloak/keycloak/blob/26.0.7/docs/guides/server/health.adoc).

### Production realm and application credentials

`db/keycloak/retedai-realm.json` remains the local development realm with its
existing weak passwords. Compose still uses the upstream image and imports only
top-level JSON files; the nested `production/` directory is not imported locally.
The production image copies only `production/retedai-realm.json`, whose web client
uses `https://retedai.diwaspandit.com.np` for its root URL and web origin, and
`https://retedai.diwaspandit.com.np/*` for login and post-logout redirects. PKCE,
the audience mapper, roles, and user identity fields are preserved.

Build the image locally with no password build arguments:

```sh
docker build -t retedai-keycloak:<commit-sha> db/keycloak/production
```

Publish that image separately when authorized and supply its versioned URI as
`KeycloakImage`. The three application passwords are independent, 32-character
Secrets Manager generated values, distinct from the master-realm bootstrap
account. ECS injects only their `password` fields into `RETEDAI_ANALYST_PASSWORD`,
`RETEDAI_APPROVER_PASSWORD`, and `RETEDAI_ADMIN_PASSWORD`. The realm contains
environment placeholders, never generated values; the entrypoint rejects missing,
short, or unresolved values before Keycloak starts. Do not export a resolved realm
or place production passwords in build arguments, command lines, logs, or Git.

Record the `KeycloakAnalystSecretArn`, `KeycloakApproverSecretArn`, and
`KeycloakAdminSecretArn` outputs. These secrets are retained on deletion,
replacement, and rollback; pass them through the corresponding `Existing...`
inputs when recreating the stack against the same database. Retrieve passwords
through authorized Secrets Manager access for later sign-in verification.

Startup import initializes a missing `retedai` realm. It skips an existing realm:
changing a secret or replacing the image does not update existing users or client
URLs. Use the explicit provisioning command below for both new and existing
realms; do not delete a populated realm or use an overriding import.

The production `retedai-case-sync` client preserves SCRUM-78's configuration:
it is confidential, enables only service accounts, disables browser and password
grants, and maps `retedai-web` into its access-token audience. Its service account
has the existing `admin` realm role required by Knowledge's document publish and
withdraw endpoints. The client secret is an independent, generated 32-character
Secrets Manager value, injected into Keycloak as `RETEDAI_CASE_SYNC_CLIENT_SECRET`.
The startup guard rejects a missing, short, or unresolved client secret. No
development client secret is copied into the production image.

`KeycloakCaseSyncSecretArn` exposes only the selected secret's ARN. Record it and
reuse it through `ExistingKeycloakCaseSyncSecretArn` on stack recreation; the
generated resource has the same deletion/replacement retention as the user
secrets. Changing this secret alone does not rotate an existing Keycloak client.
Run provisioning to apply the value, then restart Case tasks to reload credentials
when rotating it, allowing for the existing token cache.

SCRUM-85's ECS wiring supplies Case with `KEYCLOAK_SYNC_CLIENT_ID`,
`KEYCLOAK_SYNC_CLIENT_SECRET` (the same secret's `secret` JSON field), and the
private `KNOWLEDGE_SERVICE_URL`. Among application services, only Case's execution
role gains access to the client secret; Knowledge receives only `KEYCLOAK_ALLOWED_CLIENTS` containing
`retedai-web` and `retedai-case-sync`. Knowledge still validates token signatures,
issuer, audience, and roles through the unchanged verifier. These are deployment
settings for SCRUM-78's existing interfaces; no Case/Knowledge application code,
local realm, Compose, or other service configuration changes.

Realm environment substitution follows [Keycloak's import guidance](https://www.keycloak.org/server/importExport#_using_environment_variables_within_the_realm_configuration_files).

### Repeatable production realm provisioning

Run `scripts/provision_keycloak_realm.py` explicitly after Keycloak is healthy,
from a trusted VPC-connected maintenance environment with Python 3 and the AWS
CLI. It reads the production realm JSON and resolves the existing ECS stack's
administrator, three user, and case-sync secret ARNs through Secrets Manager.
The operator needs `cloudformation:DescribeStacks`, `secretsmanager:GetSecretValue`
for those secrets (and KMS decrypt permission if using customer-managed keys),
plus a working master-realm administrator. It does not create or rotate AWS
secrets and does not run automatically on container startup.

```sh
python scripts/provision_keycloak_realm.py \
  --stack retedai-ecs --region us-east-2 \
  --url http://keycloak.retedai.local:8080 --allow-private-http
```

Prefer an HTTPS administrator endpoint when available. The explicit HTTP option
accepts only private/loopback addresses; use it solely on the trusted private
network. Do not expose `/admin` through Kong to run this command. If the temporary
bootstrap account was removed, supply `--admin-secret-arn` with the ARN of the
permanent master administrator's `username`/`password` secret. Startup bootstrap
credentials cannot recover an existing master realm; use the recovery procedure
below if no administrator works.

The command creates a missing realm, adds missing roles and clients, merges the
managed client settings and named audience mappers, and adds required role grants.
It sets the three managed user passwords and case-sync client secret to the
current Secrets Manager values. It never deletes objects, replaces the realm,
or removes extra roles, clients, users, mappers, groups, MFA, or role grants.
Existing user profiles and disabled states are preserved. Existing client
attributes and mapper configuration outside the managed keys are preserved.
Only the top-level realm settings present in the production JSON are updated;
unlisted settings such as SMTP and custom attributes remain unchanged.

Run one provisioning process at a time. Re-running updates the same object IDs
and reapplies the managed credentials; existing password policies still apply.
The API updates are not one transaction: if a request fails, fix the reported
dependency and rerun. There is no destructive rollback. This command intentionally
does not revoke other sessions or remove administrators' additional grants.
After rotating the case-sync secret, refresh Case tasks and allow cached tokens
to expire as described above.

Passwords, administrator tokens, request bodies, and remote error bodies are not
printed or written to files. Requests refuse redirects so credentials cannot be
forwarded to another endpoint. Do not enable HTTP body tracing or shell tracing
around this command. Success prints one generic completion message; errors
report only a safe summary/HTTP status.

Local safety tests: `python -B -m unittest discover -s scripts/tests -p test_provision_keycloak_realm.py -v`.
The updates use Keycloak's [Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html),
rather than an import that skips or overwrites the existing realm.

### Preserve and reuse bootstrap credentials

The generated bootstrap secret has both `DeletionPolicy: Retain` and
`UpdateReplacePolicy: Retain`. It survives stack deletion, creation rollback,
or resource replacement. Retention does not reset a Keycloak password or
automatically reconnect a recreated stack to the original secret.

Record the `KeycloakBootstrapAdminSecretArn` output before deleting the stack.
When recreating it against the same RDS database, pass that ARN as
`ExistingKeycloakBootstrapAdminSecretArn`. The template reuses it for task
injection, IAM permissions, and the output, without creating another secret.
The existing secret remains externally managed and is not deleted by this stack.
After a failed first deployment, locate the retained secret by its CloudFormation
stack tags in Secrets Manager if no output was available. Reuse it on the retry.
During ordinary updates, keep the existing parameter value; do not edit the
generated password settings as a way to rotate an administrator's password.

### Recover administrator access

1. If the password was forgotten, first retrieve the selected secret through
   authorized Secrets Manager access. Do not print it in logs or save it in the
   repository. If another administrator can sign in, use that account to repair
   access and keep the stored credentials in sync.
2. If no administrator works and the secret is missing or no longer matches,
   schedule Keycloak-only maintenance. Temporarily set its scalable target's
   minimum and maximum to zero, an exception to normal one-instance operation.
   Wait until the service has zero desired, running, and pending tasks. Stopping
   an individual task is insufficient because ECS would replace it. All Keycloak
   nodes must be stopped for offline recovery; leave other services running.
3. Run one authorized, temporary Fargate task with the same Keycloak image,
   `KC_DB=postgres`, database secret, private subnets, and task security group.
   Replace both bootstrap secret references with a fresh recovery secret's
   `username` and generated `password`, injected as `KC_BOOTSTRAP_ADMIN_USERNAME`
   and `KC_BOOTSTRAP_ADMIN_PASSWORD`. Grant its execution role access to that
   secret, and override only this task's command with:

   ```text
   bootstrap-admin user --username recovery-admin --password:env KC_BOOTSTRAP_ADMIN_PASSWORD --no-prompt=true
   ```

   Use an unused recovery username. Do not put the password in the command or
   ordinary task environment overrides. Wait for the recovery task to exit
   successfully before restarting the service.
4. If the original secret is missing, first set
   `ExistingKeycloakBootstrapAdminSecretArn` to the available recovery secret's
   ARN so the service can inject credentials and start. Restore Keycloak's
   scalable-target bounds to one and wait for a healthy task. Sign in as the
   temporary recovery administrator to repair permanent admin
   access, or reset `bootstrap-admin` to the generated password stored in the
   retained secret. If the original secret cannot be recovered, create a new
   secret with the repaired account's `username` and `password`, and configure
   `ExistingKeycloakBootstrapAdminSecretArn` to use it. Merely changing the secret
   and restarting Keycloak never resets a password in an existing master realm.
5. Verify the repaired account works and that the deployed service uses the
   permanent administrator secret, then delete the temporary recovery account,
   temporary task definition, recovery secret, and temporary IAM access. Keep
   the active administrator secret. Remove the initial temporary bootstrap
   account once permanent admin access is established.

Recovery follows [Keycloak 26.0's admin recovery procedure](https://github.com/keycloak/keycloak/blob/26.0.7/docs/guides/server/bootstrap-admin-recovery.adoc).

## Auto-scaling policies

Every current ECS service is registered for the
`ecs:service:DesiredCount` scalable dimension. The six application policies track the ECS
service's average CPU utilization, but their capacity bounds, targets, and
cooldowns reflect their different workloads. The values below are initial
operating points and should be reviewed against CloudWatch metrics after load
testing.

| Service | Minimum | Maximum | CPU target | Scale out | Scale in | Reasoning |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Kong | 1 | 3 | 55% | 30s | 180s | The single public entry point needs spare CPU and fast scale-out, while slow scale-in avoids churning the routing layer. |
| Web | 1 | 4 | 65% | 30s | 120s | Next.js requests are comparatively fast, so the web tier can run hotter and add or remove inexpensive capacity quickly. |
| Auth | 1 | 3 | 60% | 30s | 180s | Token verification can create short CPU bursts; rapid scale-out preserves login and API latency, with conservative scale-in. |
| Case | 1 | 3 | 65% | 60s | 180s | CRUD work is partly database-bound, so a higher CPU target and moderate cooldown avoid scaling on brief request bursts. |
| AI | 1 | 2 | 45% | 120s | 300s | Provider calls are slow and expensive. The lower target adds headroom, while the small maximum and long cooldowns limit provider concurrency, rate-limit pressure, and cost. |
| Knowledge | 1 | 3 | 50% | 60s | 240s | Search, chunking, and embedding work mix CPU, database I/O, and provider I/O; extra headroom and cautious scale-in protect longer jobs. |

The minimum of one keeps every endpoint responsive. The maximums cap Fargate
and external-provider costs. CPU is used consistently because only Kong is
attached to the ALB; `ALBRequestCountPerTarget` cannot measure the internal web
or API services independently. If per-service request or in-flight-work metrics
are added later, AI and the internal request-driven services should be the first
candidates for custom target tracking.

`DesiredCount` is deliberately absent from the ECS service, task definitions,
and deployment commands. Application Auto Scaling owns the count after service
creation, so a CloudFormation update cannot reset a count chosen by the scaler.
The rolling deployment percentages control replacement capacity only; they do
not set the steady-state task count.

## Stack inputs

| Input | Where to get it |
| --- | --- |
| ApplicationSubnetIds, TaskSecurityGroupId | Outputs of the foundation stack |
| CloudMapNamespaceId, CloudMapNamespaceName | Outputs of the same foundation stack |
| VpcResolverAddress | DNS resolver for the foundation VPC |
| KongTrustedProxyCidrs | Comma-separated private IPv4 CIDRs of the ALB's public subnets, obtained from the foundation subnet IDs. The current foundation uses `10.42.0.0/24,10.42.1.0/24`; verify before deployment. Do not trust the whole VPC or `0.0.0.0/0`. |
| KongTargetGroupArn | `KongTargetGroupArn` output of the `retedai-alb` stack. Only Kong attaches to it. |
| KongImage, WebImage, AuthImage, CaseImage, AiImage, KnowledgeImage | ECR image URIs. Use a versioned tag or digest. |
| AuthDatabaseUrlSecretArn, CaseDatabaseUrlSecretArn, AiDatabaseUrlSecretArn, KnowledgeDatabaseUrlSecretArn | Outputs of the RDS stack. Apply the application schemas before verifying database-backed routes. |
| KeycloakUrl, KeycloakIssuer, KeycloakRealm, KeycloakClientId | Deployed Keycloak settings. The issuer must match the access token's issuer exactly. |
| OpenAiApiKeySecretArn, AnthropicApiKeySecretArn, KnowledgeCacheUrlSecretArn | Optional secret ARNs for the configured providers and shared cache. Each secret contains the raw value for its environment variable. |

The stack creates IAM roles, so acknowledge `CAPABILITY_IAM` when creating the
change set. It uses the foundation's private networking and the existing ALB
for public ingress. Each application service registers its own Application
Auto Scaling target and target-tracking policy; Keycloak registers a target
bounded to one instance. AWS creates
or reuses the ECS Application Auto Scaling service-linked role when the targets
are registered.

Kong is the only service attached to the public ALB. Its proxy receives traffic
on port `8000`; its status listener binds to `0.0.0.0:8100` for the target
group's `/status/ready` health check. The Kong service uses a 120-second health
check grace period so a cold Fargate task can start before ECS evaluates load
balancer health.

### Keycloak public routes (SCRUM-85)

Kong routes `/realms` and `/resources` to
`http://keycloak.<CloudMapNamespaceName>:8080` through `KEYCLOAK_SERVICE_URL`.
Both paths are preserved. In production, Host and X-Forwarded-Host are pinned
to the configured `KeycloakHostname` through `KEYCLOAK_PUBLIC_URL`. They take
precedence over the unchanged `/` web catch-all; the existing `/api/*` routes
are unchanged. No Keycloak `/admin` or management-port route is added.

The ALB terminates HTTPS and sends HTTP to Kong. ECS sets `KONG_TRUSTED_IPS`
only to the ALB subnet CIDRs and uses `X-Forwarded-For` with recursive real-IP
handling. Kong accepts the ALB's HTTPS scheme/port and forwards them to Keycloak,
which already uses `KC_PROXY_HEADERS=xforwarded` and the fixed public HTTPS
hostname. Do not use an internet-wide or whole-VPC trust range: an untrusted
direct request must not be able to spoof HTTPS headers. The existing security
groups restrict public ingress to the ALB and permit private Kong-to-Keycloak
traffic on 8080. No ALB listener or security-group changes are needed.

The Keycloak route's Post-Function overwrites Kong's upstream host variables.
Trusting the ALB alone does not sanitize a client-supplied X-Forwarded-Host;
without this override, Keycloak's dynamic backchannel URLs could use a fake host.
The override leaves Kong's trusted HTTPS scheme/port handling intact and does
not run on application routes. The renderer rejects malformed public origins
before inserting the configured hostname into Lua. With no public origin set
(Compose), the function is a no-op and local Host handling stays unchanged.

Rebuild and publish the Kong image separately when authorized, then update the
ECS stack with that image and `KongTrustedProxyCidrs`. Backend `KeycloakUrl`
can use the internal address; browser `NEXT_PUBLIC_KEYCLOAK_URL` remains
`https://retedai.diwaspandit.com.np` and the issuer remains that origin plus
`/realms/retedai`. After deployment, verify discovery, the login page and its
`/resources` assets, secure cookies, and login/logout with the production realm.

Compose is unchanged. The Kong startup script defaults its new upstream to
`http://keycloak:8080`; local browser configuration and Keycloak's advertised
`http://localhost:8180` origin remain unchanged. Compose does not enable trusted
proxy headers. Native Kong settings follow its
[trusted proxy configuration](https://developer.konghq.com/gateway/configuration/#trusted_ips).

Run the isolated routing regression tests with
`python -B gateway/tests/test_keycloak_routes.py`. They require Docker and cached
`kong:3.9` and `node:22-alpine` images, use an internal network and no host ports,
and remove only their own temporary containers, network, and image. They cover
spoofed hosts, trusted/untrusted HTTPS headers, local defaults, existing routes,
and invalid public-origin configuration without touching Compose or AWS.

## Package the nested template

From the repository root, replace `YOUR_ARTIFACT_BUCKET` with an existing S3
artifact bucket for the deployment:

```sh
aws cloudformation package \
  --template-file docs/deploy/ecs.yaml \
  --s3-bucket YOUR_ARTIFACT_BUCKET \
  --output-template-file /tmp/retedai-ecs-packaged.yaml
```

Use the packaged template and the stack inputs above to create the parent
stack's change set. The package command uploads the shared template and rewrites
its local path to an S3 URL. Repackage after editing either template and apply
updates through the parent stack. If the earlier flat template was already
deployed, review the change set before applying this refactor. The resources
move under new nested stacks and CloudFormation can treat them as replacements.

## Secrets and AI provider (SCRUM-87)

The selected provider for case analysis is the OpenAI API. The existing
`call_openai_analysis` implementation validates structured results and records
the model in `source_model`. Its default model is `gpt-5-mini`. Knowledge
embeddings also use OpenAI. This choice reuses the existing integrations.
The OpenAI API project pays for these requests separately from AWS.

Store the raw OpenAI API key as a plaintext secret value in AWS Secrets Manager
in the deployment region. Supply the secret's ARN through
`OpenAiApiKeySecretArn` when updating the parent ECS stack. Both the AI and
Knowledge nested stacks receive that ARN. Each execution role grants
`secretsmanager:GetSecretValue` for its assigned secrets, and ECS injects the
value as `OPENAI_API_KEY` when starting the container. The key belongs in
Secrets Manager and the container environment. Keep it out of build arguments,
the browser bundle, templates, and deployment evidence.

The current execution policies support the AWS-managed
`aws/secretsmanager` encryption key. A secret encrypted with a customer-managed
KMS key also requires a scoped `kms:Decrypt` permission and appropriate key
policy access. After replacing a secret value without changing its ARN, force
new deployments of AI and Knowledge so fresh tasks retrieve it.

Database URLs already use Secrets Manager references. Review any authenticated
cache URL the same way. Keycloak hosting, credentials, realm configuration,
and public routing are owned by SCRUM-85. Automation was removed by SCRUM-86.
The environment example is at `docs/development/.env.example`.

### Deployment evidence

- Local configuration checks passed on November 18, 2026. Compose preserves the
  local defaults and accepts the deployed hostname for Web and all four backend
  issuers. Structural checks confirmed that AI and Knowledge receive the same
  OpenAI secret ARN, use scoped retrieval permissions, and inject it into
  `OPENAI_API_KEY`. These checks inspect configuration without retrieving the
  secret or calling the provider.
- The student reported creating the OpenAI secret and a successful parent ECS
  stack update on November 18, 2026. Live task injection remains to be verified.
- OpenAI API project owner and key creator is Ruben Luna. The agreed budget is
  USD $5 for the sprint, covering AI analysis and Knowledge embeddings. Ruben
  reported configuring a USD $4 notification and enabling the enforced cutoff.
  The intended cutoff is USD $5. OpenAI project limits are monthly, so track the
  sprint total separately if it spans a monthly reset or includes other usage.
- Deployed login and the real-analysis acceptance check depend on SCRUM-85.
  The public login path currently loops because Keycloak is not deployed or
  routed at that hostname.
- After SCRUM-85, compare the token's `iss` with `KeycloakIssuer` for every
  backend. Verify login, authenticated case retrieval, real analysis, and
  saved-analysis retrieval. Record the HTTP results and `source_model` without
  capturing tokens or secret values.
- Confirm deployed database and Keycloak credentials have been replaced from
  development defaults before closing SCRUM-87.

### Keycloak configuration handoff to SCRUM-85

For the selected shared public hostname, build Web with
`NEXT_PUBLIC_KEYCLOAK_URL=https://retedai.diwaspandit.com.np`. The matching ECS
parent input is
`KeycloakIssuer=https://retedai.diwaspandit.com.np/realms/retedai`.
All four backends receive that same issuer through the nested template.
`KeycloakUrl` is the reachable base URL used to fetch signing keys and can use
an internal address supplied by SCRUM-85. The issuer remains the exact public
value Keycloak places in tokens.

Compose now accepts `KEYCLOAK_ISSUER` and passes the `NEXT_PUBLIC_KEYCLOAK_*`
settings as Web build arguments. With these unset, it preserves the local
Keycloak port, realm, and client defaults. Public Web settings are embedded at
build time, so rebuild and deploy the Web image after changing them. For ECR
builds outside Compose, pass the build arguments explicitly.

Once SCRUM-85 deploys Keycloak and routes its public endpoints, compare the
discovery document's `issuer`, a newly issued token's `iss`, and the four
backend tasks' `KEYCLOAK_ISSUER` values. Compare the full strings, including
scheme, realm path, and any trailing slash. Record successful authenticated
requests to all four services. This live issuer verification remains pending.

#### SCRUM-88 verification handoff

On 2026-11-20, the public Keycloak discovery path returned HTTP 404, and no
deployed admin-role account was available to the SCRUM-88 tester. This blocks
deployed seeding, the Keycloak auth check, and authenticated UI workflows; it
does not establish whether the Keycloak ECS service itself is healthy.

Before handing Keycloak verification back to SCRUM-88, provide:

- A healthy production-mode Keycloak service and public routing for the
  `retedai` realm, including `/realms` and `/resources` through the public
  hostname.
- A discovery document whose `issuer` exactly matches
  `https://retedai.diwaspandit.com.np/realms/retedai`, plus matching
  `KEYCLOAK_ISSUER` values on all four backend services.
- Non-default analyst, approver, and admin-role accounts, and a secure way for
  the tester to obtain the required tokens. Do not put credentials or tokens in
  source control, screenshots, or chat.
- The internal `KeycloakUrl` used by backend services to retrieve signing keys.

After that handoff, SCRUM-88 can run `scripts/test_keycloak_auth.ps1`, seed with
an admin token, and run `scripts/smoke_test.py` with the approver role. The smoke
test creates, approves, and resolves a case, so it must only be run when that
test data is acceptable in the deployed environment.

## Verify after deployment

1. In ECS, open the cluster from the stack output. Confirm the six application
   services and Keycloak have
   completed their deployments and their running tasks report healthy. Check the
   service events and the service's CloudWatch log group if a task fails to start.
2. In Cloud Map, open the foundation namespace. Verify the seven names
   (`kong`, `web`, `auth`, `case`, `ai`, `knowledge`, and `keycloak`) have registered task instances.
3. In the `retedai-alb` target group, confirm that only Kong task IPs are
   registered on traffic port `8000` and report healthy through port `8100` at
   `/status/ready`.
4. From an authorized client that can reach Kong inside the VPC, use
   `http://kong.retedai.local:8000` as the base URL. Use the configured namespace
   if it differs. Check the paths below and verify that each response comes from
   the expected upstream.

   | Kong path | Upstream | Expected |
   | --- | --- | --- |
   | `/` | Web | The web app loads. |
   | `/api/auth/health` | Auth | HTTP 200. |
   | `/api/cases` | Case | HTTP 200 with a valid token for a user allowed to list cases. |
   | `/api/ai/health` | AI | HTTP 200. |
   | `/api/knowledge/health` | Knowledge | HTTP 200. |

5. From the public internet, verify that
   `https://retedai.diwaspandit.com.np` reaches Kong and no longer returns the
   ALB's empty-target `503` response.
6. Sign in and open a case. Check saved analysis and Knowledge search with an
   authorized account to verify the database-backed paths as well.
7. Verify each service's scaling target and policy. The first command must show
   seven targets with the documented minimum and maximum capacities, including
   Keycloak's one-to-one bounds; the second
   must show six `TargetTrackingScaling` policies with different targets and
   cooldowns.

   The repository's read-only verifier checks the six application policies and
   each application service's
   desired and running counts, the target-tracking alarms, and every deployed
   parent/nested template for a forbidden `DesiredCount` property. Check Keycloak's
   one-task bounds, health, and stop-first deployment settings separately:

   ```sh
   python -m pip install boto3
   python scripts/verify_ecs_autoscaling.py \
     --region us-east-2 \
     --stack retedai-ecs
   ```

   ```sh
   aws application-autoscaling describe-scalable-targets \
     --service-namespace ecs \
     --region us-east-2 \
     --no-cli-pager

   aws application-autoscaling describe-scaling-policies \
     --service-namespace ecs \
     --region us-east-2 \
     --no-cli-pager
   ```

8. Generate sustained CPU load against one service in a controlled test
   environment. Confirm its desired count rises without exceeding its maximum,
   then returns to one after load stops and the scale-in cooldown expires. Check
   the ECS service events and CloudWatch alarms created by target tracking. Do
   not run an uncontrolled load test against the shared demo environment or the
   external AI providers.

   After the count changes, require live scaling evidence from the preceding 30
   minutes:

   ```sh
   python scripts/verify_ecs_autoscaling.py \
     --region us-east-2 \
     --stack retedai-ecs \
     --require-recent-activity-minutes 30
   ```
