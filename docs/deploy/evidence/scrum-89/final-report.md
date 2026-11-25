# SCRUM-89 Task 12: Auto-Scaling Verification Report

## Executive summary

On November 20, 2026, the ReTedAI Case service was tested under sustained,
authenticated load in the `us-east-2` deployment. A k6 test generated 72,240
successful requests over 10 minutes. During the run, the Case service scaled
from one task to three tasks while AI, Auth, Keycloak, Knowledge, Kong, and Web
each remained at one task. After the load stopped, the Case service
automatically returned to one task.

The available evidence therefore verifies the central auto-scaling behavior:

- containers appeared automatically under load;
- only the loaded Case service scaled;
- requests continued to return HTTP 200 while scaling; and
- the additional Case containers disappeared automatically after load stopped.

The full Task 12 acceptance package is **not yet complete**. The Case CPU graph,
ALB request-count graph, and direct cross-task RDS visibility check were not
captured. Those gaps are identified explicitly below and must not be described
as verified.

## Test environment

| Item | Value |
| --- | --- |
| Date | November 20, 2026 |
| AWS Region | `us-east-2` |
| ECS cluster | `retedai-ecs-Cluster-ttsNCQuPPrWl` |
| Loaded service | Case |
| Target endpoint | Authenticated `GET /api/cases` |
| Load tool | k6 `v2.4.0` on macOS arm64 |
| Load profile | 30 constant virtual users for 10 minutes |
| Load script | [`scripts/load/case-list.js`](../../../../scripts/load/case-list.js) |
| Raw output | [`second-load-run.txt`](second-load-run.txt) |

No password, bearer token, or secret value is stored in the test script or
evidence directory.

## Auto-scaling configuration

The Case ECS service used an active target-tracking policy:

| Setting | Value |
| --- | --- |
| Policy | `case-cpu-target-tracking` |
| Minimum capacity | 1 task |
| Maximum capacity | 3 tasks |
| Metric | `ECSServiceAverageCPUUtilization` |
| CPU target | 65% |
| Scale-out cooldown | 60 seconds |
| Scale-in cooldown | 180 seconds |
| Scale-in protection | Off |

![Case service target-tracking configuration](02-case-autoscaling-policy.png)

## Test procedure

1. Confirmed that all seven ECS services started at one running task.
2. Acquired an analyst access token without writing it to the repository.
3. Ran an authenticated smoke test against the Case list endpoint.
4. Ran the sustained k6 test with 30 virtual users for 10 minutes.
5. Observed the Case task count while also observing the other six services.
6. Stopped load generation and allowed the target-tracking policy to scale in
   without manually changing the ECS desired count.

## Load-test results

| Measurement | Result |
| --- | ---: |
| Completed requests | 72,240 |
| Completed iterations | 72,240 |
| Interrupted iterations | 0 |
| Request rate | 120.32 requests/second |
| Successful checks | 72,240/72,240 (100%) |
| HTTP request failures | 0/72,240 (0%) |
| Average response time | 248.93 ms |
| Median response time | 210.58 ms |
| p90 response time | 503.92 ms |
| p95 response time | 612.03 ms |
| Maximum response time | 4.39 s |

The k6 thresholds passed: the check success rate exceeded 99%, and the HTTP
failure rate remained below 1%.

## Evidence and observations

### 1. Baseline capacity

Before load, AI, Auth, Case, Keycloak, Knowledge, Kong, and Web each showed
`1/1 Tasks running`.

![All services at one task before load](01-baseline-all-services.png)

### 2. Case service scaled out

Under load, the Case service first showed two running tasks while the visible
Auth service remained at one.

![Case at two tasks while Auth remained at one](04-case-scaled-with-auth-unchanged.png)

The complete ECS service table then showed Case at `3/3` while all six other
services remained at `1/1`. This is the strongest evidence that scaling was
isolated to the loaded microservice.

![Only Case scaled to three tasks](06-only-case-scaled-full-table.png)

### 3. Case service scaled back in

During ECS convergence, the Case service showed two running tasks with a
desired count of one, demonstrating that ECS was removing additional capacity.

![Case scale-in transition](05-case-scale-in-started.png)

After the load ended and the evaluation/cooldown period elapsed, the complete
service table showed Case back at `1/1`. Every other service also remained at
`1/1`. No manual desired-count change was used.

![All services back at one task after automatic scale-in](09-case-scale-in-complete.png)

## Verification status

| Task 12 requirement | Status | Evidence |
| --- | --- | --- |
| Select a real-work endpoint and load tool | **Pass** | k6 against authenticated `GET /api/cases` |
| Generate enough load to scale one service | **Pass** | Case increased from 1 to 3 tasks |
| Capture ECS running count over time | **Pass** | Baseline, scale-out, and final scale-in screenshots |
| Show only the loaded service scaled | **Pass** | Full table shows Case `3/3`; every other service `1/1` |
| Maintain request correctness while scaling | **Pass** | 72,240/72,240 HTTP 200 checks; 0% request failures |
| Automatically scale back in | **Pass** | Final table shows Case returned to `1/1` |
| Capture Case CPU crossing the 65% target | **Pending** | CloudWatch/ECS graph was not captured |
| Capture ALB request count | **Pending** | ALB request-count graph was not captured |
| Prove create through one task and read through another | **Pending** | Direct two-task RDS visibility check was not performed |

## Database correctness and limitation

The successful list requests show that the Case API continued serving data
during scale-out and scale-in. They do not, however, prove that a case written
through one specific Case task was immediately read through a second specific
task. That requires a direct-IP test against two simultaneously running Case
tasks and remains pending.

The ECS services scale independently, but the shared RDS database does not
scale with them. Each service replica can add database connections and query
load, making RDS the next likely bottleneck. The planned mitigation sequence is:

1. introduce a connection pooler;
2. move the busy store to its own database instance;
3. add read replicas for read-heavy traffic; and
4. consider sharding only after the earlier measures are insufficient.

## Conclusion

The controlled test successfully demonstrates automatic, service-specific ECS
scale-out and scale-in under load. The Case service moved from `1 → 3 → 1`, the
other six services stayed at one, and all 72,240 requests passed.

This report can be used to review the demonstrated behavior, but SCRUM-89 Task
12 should remain open until the CPU, ALB, and cross-task RDS evidence rows above
are completed.
