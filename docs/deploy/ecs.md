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
