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
Keycloak is also not part of this stack; SCRUM-85 owns its ECS service and must
give it an explicit scaling policy when it is added.

## Auto-scaling policies

Every current ECS service is registered for the
`ecs:service:DesiredCount` scalable dimension. All policies track the ECS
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
| KongTargetGroupArn | `KongTargetGroupArn` output of the `retedai-alb` stack. Only Kong attaches to it. |
| KongImage, WebImage, AuthImage, CaseImage, AiImage, KnowledgeImage | ECR image URIs. Use a versioned tag or digest. |
| AuthDatabaseUrlSecretArn, CaseDatabaseUrlSecretArn, AiDatabaseUrlSecretArn, KnowledgeDatabaseUrlSecretArn | Outputs of the RDS stack. Apply the application schemas before verifying database-backed routes. |
| KeycloakUrl, KeycloakIssuer, KeycloakRealm, KeycloakClientId | Deployed Keycloak settings. The issuer must match the access token's issuer exactly. |
| OpenAiApiKeySecretArn, AnthropicApiKeySecretArn, KnowledgeCacheUrlSecretArn | Optional secret ARNs for the configured providers and shared cache. Each secret contains the raw value for its environment variable. |

The stack creates IAM roles, so acknowledge `CAPABILITY_IAM` when creating the
change set. It uses the foundation's private networking and leaves public ingress
and Keycloak hosting to their respective tasks. Each nested service registers
its own Application Auto Scaling target and target-tracking policy. AWS creates
or reuses the ECS Application Auto Scaling service-linked role when the targets
are registered.

Kong is the only service attached to the public ALB. Its proxy receives traffic
on port `8000`; its status listener binds to `0.0.0.0:8100` for the target
group's `/status/ready` health check. The Kong service uses a 120-second health
check grace period so a cold Fargate task can start before ECS evaluates load
balancer health.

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

1. In ECS, open the cluster from the stack output. Confirm all six services have
   completed their deployments and their running tasks report healthy. Check the
   service events and the service's CloudWatch log group if a task fails to start.
2. In Cloud Map, open the foundation namespace. Verify the six names
   (`kong`, `web`, `auth`, `case`, `ai`, and `knowledge`) have registered task instances.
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
   six targets with the documented minimum and maximum capacities; the second
   must show six `TargetTrackingScaling` policies with different targets and
   cooldowns.

   The repository's read-only verifier checks those values, each ECS service's
   desired and running counts, the target-tracking alarms, and every deployed
   parent/nested template for a forbidden `DesiredCount` property:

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
