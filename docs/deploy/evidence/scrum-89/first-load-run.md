# SCRUM-89 first controlled load run

## Status

**Incomplete:** the load generator and deployed scaling policy were verified,
but this run did not capture Case scaling out. The post-test cluster view still
showed seven total running tasks, one per service. This run is retained as an
honest baseline and must not be presented as proof that SCRUM-89 is complete.

## Environment

- Date: November 20, 2026
- Region: `us-east-2`
- ECS cluster: `retedai-ecs-Cluster-ttsNCQuPPrWl`
- Target: authenticated `GET /api/cases`
- Load tool: k6 `v2.4.0`, local execution on macOS arm64
- Script: [`../../../../scripts/load/case-list.js`](../../../../scripts/load/case-list.js)

## Verified before load

The ECS cluster contained seven active services. AI, Auth, Case, Keycloak,
Knowledge, Kong, and Web each showed `1/1 Tasks running`.

![All seven ECS services at one running task](01-baseline-all-services.png)

The Case service auto-scaling configuration was active with these values:

- Capacity range: 1–3 tasks
- Policy: `case-cpu-target-tracking`
- Type: target tracking
- Metric: `ECSServiceAverageCPUUtilization`
- Target: 65%
- Scale-out cooldown: 60 seconds
- Scale-in cooldown: 180 seconds
- Scale-in protection: off

![Case target-tracking policy](02-case-autoscaling-policy.png)

## Authentication and smoke test

The public Keycloak discovery endpoint returned HTTP 200. A short authenticated
smoke test used one virtual user for 15 seconds:

| Measurement | Result |
| --- | ---: |
| Requests | 187 |
| Request rate | 12.42 requests/second |
| Successful checks | 187/187 (100%) |
| HTTP request failures | 0/187 (0%) |
| Average response time | 78.96 ms |
| p95 response time | 101.9 ms |
| Maximum response time | 395.44 ms |

No access token or password is stored in the load script or evidence.

## First sustained run

The first controlled attempt used 10 constant virtual users for eight minutes.

| Measurement | Result |
| --- | ---: |
| Completed iterations | 39,277 |
| Interrupted iterations | 0 |
| Request/iteration rate | 81.81/second |
| Average iteration duration | 122.18 ms |
| Median iteration duration | 100.73 ms |
| p90 iteration duration | 203.11 ms |
| p95 iteration duration | 291.29 ms |
| Maximum iteration duration | 1.62 s |

Only the bottom portion of the final k6 output was retained for this run, so its
final checks and `http_req_failed` values are not claimed here.

## Result and evidence gaps

- The post-test ECS cluster page showed seven running tasks in total.
- No current scale-out event was captured. A visible scaling activity dated
  November 18, 2026 was older than this test and was excluded.
- The ECS embedded metric graph returned an error while retrieving graph data.
- CloudWatch subsequently returned `Failed to fetch`, so Case CPU and ALB
  request-count screenshots were not captured.
- Cross-task RDS visibility and automatic scale-in remain untested because the
  run did not establish that two Case tasks were simultaneously running.

The next run must use enough controlled load to cross the 65% Case CPU target,
capture a Case count above one while every other service remains at one, and
then capture the automatic return to one.

## Database limit

ECS tasks can scale independently, but the shared RDS database does not scale
with them. Each Case replica owns a connection pool, so database connections
and query latency become the next bottleneck. The planned sequence is a
connection pooler, a dedicated instance for the busy store, read replicas for
read-heavy traffic, and sharding only if those earlier steps are insufficient.
