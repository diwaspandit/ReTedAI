# SCRUM-89 second controlled load run

## Status

**Partial success:** the Case service visibly scaled from one task to its
maximum of three tasks while all six other services remained at one. After the
load stopped, the Case service automatically returned to one task. The CPU
graph, ALB request count, and cross-task RDS check still need evidence before
SCRUM-89 is complete.

## Test setup

- Date: November 20, 2026
- Region: `us-east-2`
- Target: authenticated `GET /api/cases`
- Load: 30 constant k6 virtual users for up to 10 minutes
- Raw output: [`second-load-run.txt`](second-load-run.txt)

## Observed scaling

During the run, the ECS service table showed the Case service with two running
tasks while the visible Auth service remained at one task. This proves that an
additional Case task appeared during the load. The screenshot is cropped and
therefore does not by itself prove that all five other services remained at one.

![Case at two tasks while Auth stayed at one](04-case-scaled-with-auth-unchanged.png)

The Case service detail then showed two tasks still running with a desired count
of one. That is evidence that the scaler had requested scale-in and ECS was
removing the additional task.

![Case scale-in started](05-case-scale-in-started.png)

At 22:08 CST, the complete ECS service table showed Case at `3/3` while AI,
Auth, Keycloak, Knowledge, Kong, and Web each remained at `1/1`. This is direct
evidence that only the loaded service scaled.

![Only Case scaled to three tasks](06-only-case-scaled-full-table.png)

After the k6 process stopped and the scale-in evaluation period elapsed, the
complete ECS service table showed the Case service back at `1/1`. AI, Auth,
Keycloak, Knowledge, Kong, and Web also remained at `1/1`. This demonstrates
that ECS automatically removed the additional Case tasks and restored the
baseline capacity without a manual desired-count change.

![Case returned to one task after automatic scale-in](09-case-scale-in-complete.png)

## Evidence still required

- Case CPU crossing the configured 65% target.
- ALB request count over the same load interval.
- A successful current scaling-activity record.
- A case created through one Case task and read through the other.
