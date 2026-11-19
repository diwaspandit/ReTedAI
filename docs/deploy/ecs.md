# ReTedAI ECS deployment

`ecs.yaml` defines the cluster and passes six sets of service inputs to
`ecs-service.yaml`. The shared template defines the task, discovery record, log
group, and deployment settings once. To change the retention policy for all six
services, edit `RetentionInDays` in `ecs-service.yaml`. Use the images built
from the deploy branch. Build the web image with
`--build-arg NEXT_PUBLIC_KEYCLOAK_URL=https://<keycloak-host>` so the browser
uses the deployed Keycloak URL. Next.js embeds that public setting at build time.

The deployed scope contains six services because SCRUM-86 removed the former
Automation and RabbitMQ components. They must not be reintroduced by this stack.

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
change set. It uses the foundation's private networking and leaves public ingress,
Keycloak hosting, and autoscaling to their respective tasks. ECS starts one task
per service by default. Task 7 owns the scaling bounds and policies.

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
