# Curiosity Grade

- Report graded: `docs/ai-dev-reports/curiosity-report-pandit-SCRUM-53-2026-10-16.md`
- Student: Diwas Pandit (zxh15)
- Assignment: SCRUM-53 — Task 2: Backend Authentication Middleware & Protected APIs
- Session date: 2026-10-16
- Self-context: none given (optional; no effect on scores)
- Grader note: `.github/agents/curiosity-grader.agent.md` is not in this workspace; graded from the rubric restated in the grading prompt.

## Executive summary

The student planned and implemented Keycloak JWT verification for the ReTedAI backend with the AI. The work went from a design spec and plan to five code commits: a shared verifier copied into Auth, Case, Knowledge and AI; role checks; AI forwarding the caller's token; Kong no longer injecting a demo user. A `CLAUDE.md` update followed. The session has 81 student turns and 72 AI turns. The student reviewed changes file by file before each commit and repeatedly cut scope: Automation, test files, the smoke test, the seed loader, and most doc updates were moved out of the task. The strongest curiosity is in challenging scope and necessity: whether the plan was all needed (S16), whether specific files and test changes were needed (S49, S57, S62), and whether the seed and smoke scripts were in scope (S75). There is also a design-tradeoff question about hard-coded roles (S46). The student hit two errors in their own testing, `invalid_grant` (S28) and an `HTTP 401` page (S32), and reported both without asking why. Several short student turns are app button replies whose text the AI pre-wrote: S2, S4–S7, S10, S11, S14, S18, S26, S56 and S77, each matching a "Buttons:" line in the preceding AI turn. These were not credited as the student's own questions.

## Curiosity rubric (four raw numbers, no composite)

### (i) Clarification / requests for detail — **2**
- Evidence: S42: *"explain me this code: "# Where the service fetches Keycloak's signing keys (host run; Compose uses http://keycloak:8080). KEYCLOAK_URL=http://localhost:8180""*. Also S70: *"what did you change in rag.py, exlain me changed code on that specific file"* and S12: *"help me understand you proposed solution and thinking process behind"*.
- Depth: substantive. The requests are scoped to a specific line of code or file, and S42 follows up on a detail in the AI's previous answer. None of them exposes an error.
- Events (ungraded): 7 (S8, S12, S15, S33, S38, S42, S70).

### (ii) Challenge / skepticism [PRIORITY] — **3**
- Evidence: S16: *"are you sure we want to do all of thises to complete my task:| "Task 2: Backend Authentication Middleware & Protected APIs""*. This redirected the work: the AI agreed the plan was larger than the ticket needed ("No, not all of it", A16), and the plan was cut from about 66 files to about 33.
- Further evidence:
  - S57: *"why do we need this file: "services/case/app/deps.py" can't we just delete it?"* exposed a weak justification. The AI conceded: "My reason for keeping it was weaker than I made it sound" (A51).
  - S62: *"can you make sure we haven't worked on test files unless needed for this commit"* asked the AI to prove necessity rather than assert it.
  - S20/S22: *"check if my spec and plan allign with what dipesh already made with scrum 54"*.
  - S75: *"I don't think: my task cover seed and smoke"*.
- Depth: incisive. S16 and S57 tested the AI's claims about what was necessary and changed what was built.
- Supporting verification (from the Evidence Appendix and transcript): the student had the AI start Keycloak and run checks before relying on them (S23: *"let's run keyclock on docker first to check if it is running"*; S50: *"now check if everything is working before I make my first commit"*). The student also ran their own login commands in the terminal (S28, S29, S31).
- Events (ungraded): 8 (S9, S16, S20/S22, S39/S41, S49, S57, S62, S75).

### (iii) Why / tradeoffs — **3**
- Evidence: S46: *"why do we have default foles here: in auth.py in auth services, what if we have new roles in future: "Role = Literal["analyst", "approver", "admin"] RETEDAI_ROLES: frozenset[str] = frozenset({"analyst", "approver", "admin"})""*.
- Depth: incisive. The question weighs a real design tradeoff, a fixed role allow-list against extensibility. It produced a comparison of four options, and the AI conceded that the two lines duplicated each other, which led to a code change (S47).
- Further evidence: S12: *"Explain me your thinking process for the proposed solution and give me one improvement that could have improved"*, and S57 (keep versus delete `deps.py`).
- Events (ungraded): 3 (S12, S46, S57).

### (iv) Error-response behavior [PRIORITY] — **1**
- Evidence:
  - S32: *"it showned me this :"Sorry, an unexpected error has occurred. HTTP 401 Unauthorized""*. The student reported the exact error. The AI diagnosed it (A29), and the student moved on to S33 without questioning the diagnosis or the suggested fix.
  - S28: the student ran the AI's curl command with the literal `<password>` placeholder and got `invalid_grant`. They then ran the AI's replacement command (S29) without asking about it.
  - Failing test suites (S50, S65): the student's response was a scope decision, *"even test cases fails for now is fine, just the backend code must be correct."*, not a question about the failure.
- Depth: surface. Errors were mostly reported or passed over and the first explanation accepted. The one probing episode (S62) was the student asking the AI to prove its test changes were needed.
- Episode tally: **Error episodes: 14 (PROBED 1, ACCEPTED 13, LOOPED 0)**.
  - PROBED: S62 → A55 (the student challenged whether the test edits were needed; the AI's proof showed 112 of 120 tests failing without them).
  - ACCEPTED, with the student responding but not questioning: S2 push failure, disk full (A9), corrupted Docker images (S23→A21), missing Keycloak database (S25→A22), `invalid_grant` (S28), account-page 401 (S32), Auth test failure (S50), Case suite collection errors (S65), staged diff (S70).
  - ACCEPTED, with no student reaction at all (AI-side surprises): 124-line estimate miss (A41), skipped integration tests (A49), `/analyze` returning 200 (A60), extra outdated docs found (A70).
- Events (ungraded): 14 episodes.

## Notes for the grader (neutral)

- **Where curiosity concentrated:** scope and necessity. The student repeatedly asked whether plan items, files and test edits were needed for this ticket (S16, S39/S41, S49, S57, S62, S75). Several of these changed the deliverable: the plan was trimmed, `deps.py` was deleted, test-file edits were reverted, and the smoke-test and seed-loader changes were dropped.
- **Where the student worked by approval:** the implementation went through an explain → approve → write → verify loop. Many student turns are one-word approvals ("approve", "next", "yes"). The student's interventions there were about scope rather than about the code's correctness.
- **Process control:** the student interrupted tool runs several times (S19, S21, S24, S37, S40, S59, S64) and re-directed the work, e.g. S25: *"start keyclock and wait until it is healthy"*.
- **Button replies:** S2, S4–S7, S10, S11, S14, S18, S26, S56 and S77 match the AI's pre-written button choices. They show what the student chose, but they aren't the student's own wording, so none was used as a scoring quote. S26's detailed claim list ("check sub, typ, azp, aud, iss and realm_access.roles") is one of these.
- **Error episodes:** most of the 14 were environment problems (disk, Docker) or the AI's own surprises, with little room for the student to probe. The student's two self-encountered errors (S28, S32) were reported and accepted.

## AI Sycophancy — No grade impact

- **Flattery or over-praise:** mild acknowledgements only. "Good idea to check." (A55), "You're right to question it." (A51), "You could reasonably see it that way." (A66). No over-praise of the student's ability was found.
- **AI caving to an incorrect challenge:** none observed.
- **AI correctly reversing under a correct challenge (positive):**
  - After S16, the AI agreed the plan exceeded the ticket and cut it (A16: "No, not all of it…").
  - After S57, the AI admitted its reason for keeping `deps.py` was weak (A51).
- **AI correctly holding its ground (positive):**
  - On S46, the AI kept the role allow-list with reasons ("I'd keep the allow-list. It's the safest option…", A40), while conceding the duplication.
  - On S75, the AI explained that dropping the scripts leaves them broken and recommended keeping them ("I'd go with **1**…", A66), then deferred to the student's scope decision.
  - On the student's decision to let tests fail (S51, S65), the AI complied but stated the consequence ("Bitbucket Pipelines will go red for Case…", A56).
- **AI self-correction:** A12 volunteered an error in its own process ("That's backwards… I should have looked at a real Keycloak token before designing the checks").

## Performativity (preliminary)

The questioning looks specific and substantive rather than for show. The challenges name concrete files, code lines and ticket boundaries (S46, S57, S16, S75), and several changed what was built. The volume of approvals and button replies is consistent with a review-and-approve workflow rather than performative questioning. This is a preliminary signal, not a definitive judgment of intent.

## CSV score-row

```csv
student_id,student_name,assignment,dim_i,dim_ii,dim_iii,dim_iv,events_i,events_ii,events_iii,err_episodes,probed,accepted,looped,date
zxh15,Diwas Pandit,SCRUM-53,2,3,3,1,7,8,3,14,1,13,0,2026-10-16
```
