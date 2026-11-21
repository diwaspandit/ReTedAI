# SCRUM-89 auto-scaling evidence

Start with the consolidated [Task 12 verification report](final-report.md).

Store the screenshots and test summaries for the controlled ECS load test in
this directory. Do not include passwords, bearer tokens, secret values, or AWS
account numbers in any evidence.

Current evidence:

1. `01-baseline-all-services.png` — all seven ECS services at one running task.
2. `02-case-autoscaling-policy.png` — Case scaling bounds and CPU target.
3. `04-case-scaled-with-auth-unchanged.png` — Case at two running tasks while Auth stayed at one.
4. `05-case-scale-in-started.png` — Case still had two running tasks after desired count returned to one.
5. `06-only-case-scaled-full-table.png` — Case reached three tasks while all six other services stayed at one.
6. `09-case-scale-in-complete.png` — Case automatically returned to one task after load stopped; all six other services remained at one.

Still required before SCRUM-89 is complete:

7. `03-case-cpu-scale-out.png` — Case CPU crossing its target.
8. `07-alb-request-count.png` — ALB request count during the load window.
9. `08-cross-task-rds-state.png` — a case created through one task and read through another.

See `first-load-run.md` and `second-load-run.md` for the controlled runs and
their remaining gaps.

