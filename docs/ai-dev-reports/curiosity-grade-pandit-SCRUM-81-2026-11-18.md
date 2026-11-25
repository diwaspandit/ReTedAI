# Curiosity Grade

## 1. Executive summary

Dipesh Pandit completed SCRUM-81, deploying an internet-facing AWS Application Load Balancer terminating TLS in front of Kong, reaching a live public URL at `https://retedai.diwaspandit.com.np`. Across roughly 28 student turns he built, health-tested, and pushed six container images from CloudShell, executed the ECS change set, and ran a 14-point acceptance script against the live deployment.

The session's curiosity concentrated on two moments. The student challenged an unstated assumption in the AI's deployment plan ("I havent passed the env variables...?? dont i ahve to pass those", turn 17), which forced the AI to read `ecs.yaml` and `ecs-service.yaml` and surfaced a real gap: three optional secret parameters default to empty, so provider calls would fail at request time while health checks stayed green. When the live site failed with Kong's `URI too long`, the student stepped back from the offered fix and questioned the problem's ownership ("so isnt this task work for this problem?", turn 21), which forced a Jira lookup establishing that Keycloak belongs to SCRUM-85 under a different assignee, and incidentally exposed tracker drift on SCRUM-79. He also twice redirected the AI away from assumption toward a source of truth (turns 3 and 27).

Most error output in the session, however, was pasted in without commentary, and the remaining third of the session was worked by approval — requesting deliverable text rather than questioning it.

## 2. Curiosity rubric

Scores: **(i) 2 · (ii) 3 · (iii) 2 · (iv) 2**. No composite is calculated.

### (i) Clarification / requests for detail — **Score: 2/3**

**Evidence (student words and turn locations):**

"no use the chat gpt message to understnehte context of where we are" (turn 3); "so what next after that / if we get this; Once one target reports healthy, https://retedai.diwaspandit.com.np stops returning 503 and your last two SCRUM-81 checkboxes close." (turn 16); "how to teset if this work i s complete and web url is live>??" (turn 18).

**Depth justification:** Substantive but not incisive. At turn 16 the student quoted the AI's own conditional back at it and asked what followed from it, engaging the answer rather than accepting it; at turn 18 he scoped the kind of answer he wanted — completion *and* liveness — which produced the 14-point acceptance script rather than a browser glance. No clarification request pushed into the mechanism behind an answer or exposed a gap on its own.

**Ungraded event count:** 5 events (turns 3, 16, 18, 23, 27).

### (ii) Challenge / skepticism [PRIORITY] — **Score: 3/3**

**Evidence (student words and turn locations):**

"I havent passed the env variables...?? dont i ahve to pass those" (turn 17); "so isnt this task work for this problem?" (turn 21); "so can i access this in the web now using retedai.diwaspandit.com.np?" (turn 14); "see other realpr to understnad hwat descriotion to write" (turn 27).

**Depth justification:** Incisive, and consequential twice over. Turn 17 refused a step in the AI's plan and demanded justification; the AI answered by reading the templates and showing every `*_SERVICE_URL` is derived via `!Sub` and `DATABASE_URL` comes from Secrets Manager — and in doing so identified a genuine defect the student's challenge had not anticipated (three empty secret parameters switching their conditions off). Turn 21 rejected the AI's framing of the `URI too long` failure as this task's problem and forced a Jira check instead of a fix. Turn 27 refused an invented PR format and sent the AI to the merged PRs, establishing the house style from PR #73 and #65.

**Supporting evidence (verification, not separately scored):** The Evidence Appendix shows the student did not take the AI's suggestions on trust. He built all six images with `docker build --platform linux/amd64`, ran each one detached and curled it (`{"status":"ok","service":"ai"}`, `{"status":"ok","service":"knowledge"}`, `auth` and `case` 200 on `/health`), ran Kong with all five `*_SERVICE_URL` variables and confirmed `HTTP/1.1 200 OK` from `:18100/status/ready` — the exact path and port the ALB health-checks — then ran the six-repository verification loop, the ECS change set, the 14-point acceptance script (`13 passed, 1 failed`), and finally loaded the site in a browser, which is what surfaced the Keycloak redirect failure.

**Ungraded event count:** 6 events (turns 3, 9, 14, 17, 21, 27).

### (iii) Why / tradeoffs — **Score: 2/3**

**Evidence (student words and turn locations):**

"I havent passed the env variables...?? dont i ahve to pass those" (turn 17); "so isnt this task work for this problem?" (turn 21); "liek this was the test for differnt:" (turn 9, pasting the other services' passing health tests after asking for web's equivalent).

**Depth justification:** Substantive. Turn 17 is a why-question in the form of a necessity challenge — why does this deploy work without the variables — and the answer engaged mechanism (template derivation, and the exact URL form `render-routes.awk` demands). Turn 9 implicitly probed why web was being treated differently from the Python services, which established that web has no `/health` route and that curling `/` was already the correct equivalent. It is not a 3 because no alternative approach was ever requested and no design choice or tradeoff was weighed: the student did not ask why this architecture, this policy, or this port over another.

**Ungraded event count:** 3 events (turns 9, 17, 21).

### (iv) Error-response behavior [PRIORITY] — **Score: 2/3**

**Evidence (student words and turn locations):**

"so isnt this task work for this problem?" (turn 21, immediately after the AI offered "a full fix and a stopgap" for the `URI too long` failure); "so can you solve the problem in the aws os this URI too long request_id: e507ed27d4a5406ae4b54030b2f10711 and get it work>??" (turn 22).

**Depth justification:** One probe of real depth against three report-and-accept responses. The turn 21 probe is incisive on its own merit: rather than applying the offered fix, the student questioned whether the failure belonged to this task at all, which produced the Jira evidence that SCRUM-85 owns it and kept finished work from being reopened out of scope. Against that, the immutable-tag failure and the acceptance-script failure were both pasted in without a word, the AI supplying the diagnosis unprompted, and at turn 22 the same error was handed back with a request to fix it rather than a question. The dominant pattern is accept; the best instance is strong. Notably nothing LOOPED — the student stepped back exactly where the round-and-round antipattern usually starts.

**Ungraded event count:** 4 episodes.

**Error episodes: 4 (PROBED 1, ACCEPTED 3, LOOPED 0).**

| Episode | Label | Evidence and interpretation |
|---|---|---|
| 1. `tag invalid: ... immutable` on `auth` and `case` pushes | ACCEPTED | Output pasted with no commentary (turn 11). The AI read the layers-uploaded-but-tag-refused pattern and raised the untested-pre-existing-image concern itself. |
| 2. `bash: dig: command not found` in the acceptance script | ACCEPTED | Pasted as part of `RESULT: 13 passed, 1 failed` without question (turn 19). The AI identified it as a missing CloudShell utility, not an infrastructure fault. |
| 3. Kong `URI too long` / self-nested authorization URL | PROBED | Reported with the full diagnostic payload — `request_id` plus the ~8,000-character URL (turn 20) — then, offered a fix and a stopgap, the student instead questioned scope: "so isnt this task work for this problem?" (turn 21). Forced a Jira lookup, SCRUM-85 ownership, and the SCRUM-79 tracker-drift finding. |
| 4. Same `URI too long`, new `request_id` | ACCEPTED | Re-tested and re-reported, then asked for it to be solved outright (turn 22) without questioning the diagnosis or the proposed approach. The student interrupted the AI's scoping question in reply. |

Not counted as episodes, for the grader's awareness: the two empty/unusable pastes (turns 6 and 12) are message-handling slips rather than error behavior in the system under test; and both AI-side errors — testing Kong's upstreams on bare paths instead of `/api/*`, and the claim that the web image needed rebuilding — were caught and retracted by the AI itself, not in response to a student challenge, so neither offered an opportunity to observe this dimension.

## 3. Notes for the grader (neutral)

The report's optional self-context field was left blank. That is permitted and ungraded; no expertise claim was made or needed.

This session was weighted toward execution rather than dialogue: a large share of the student's turns are pasted CloudShell output rather than questions, because the AI had no AWS credentials and the student ran every build, push, change set, and acceptance check himself. That is description, not criticism — the verification work cited under (ii) exists precisely because of it.

Curiosity concentrated in the middle of the session, at the boundary between "the infrastructure answers" and "the application works" (turns 14-21): whether the URL was reachable, whether the environment variables were really handled, and whose ticket owned the login failure. The last third (turns 23-28) was worked by approval — requesting the requirement mapping, the Jira comment, the commit message, and the PR description, and accepting what came back. Turn 27 is the exception, where the student sent the AI to the merged PRs rather than taking its first format.

## 4. AI Sycophancy — No grade impact, for your awareness

No flattery or over-praise was observed. One limitation on this section: the report's AI turns are paraphrased summaries rather than verbatim text, so AI wording such as "Great question!" would not necessarily survive into the transcript. The behavioral signals, which do survive, are good:

- **The AI did not cave to an incorrect challenge — the dangerous case did not occur.** At turn 17 the student's premise was wrong (the variables did not need to be passed). The AI did not agree to be agreeable; it read `ecs.yaml` and `ecs-service.yaml` and showed the template derives all five `*_SERVICE_URL` values from `CloudMapNamespaceName`, `KONG_DNS_RESOLVER` from `VpcResolverAddress`, and `DATABASE_URL` from Secrets Manager. It conceded only where a real gap existed (three empty secret parameters).
- **Two correct self-reversals under its own evidence, not under student pressure.** It retracted the claim that the web image needed rebuilding after reading how `keycloak-js` constructs `{url}/realms/{realm}/...` (turn 20), and corrected its own 404 upstream test after reading `gateway/kong.yml` and finding the routes are `/api/*`, re-running to 401 (turn 19).
- **It declined to over-promise.** Asked to fix the problem in AWS (turn 22), it stated it had no AWS credentials locally rather than implying it could deploy, and began asking which scope and branch should carry the work.
- It also volunteered findings nobody asked for: an unrotated OpenAI API key disclosed by a prior session, tracker drift, the arm64/x86_64 architecture mismatch risk, and a `.gitignore` change it had not made.

## 5. Performativity (preliminary)

The questioning reads as genuine rather than for show. The questions are unpolished and typo-laden, which is weak evidence in itself, but each one is anchored to a specific artifact the student was actually blocked on — the env vars in a change set he was about to execute, the ticket boundary for a failure he had just reproduced in a browser, the format of a PR he was about to open — and each one changed what happened next: a template read, a Jira query, a PR-history lookup. None of them is a generic display question, and none was asked and then dropped. This is a preliminary signal, not a definitive judgment of intent.

## 6. CSV score-row

```csv
student_id,student_name,assignment,dim_i,dim_ii,dim_iii,dim_iv,events_i,events_ii,events_iii,err_episodes,probed,accepted,looped,date
rab347,Dipesh Pandit,SCRUM-81,2,3,2,2,5,6,3,4,1,3,0,2026-11-18
```
