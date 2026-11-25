# Curiosity Grade — Diwas Pandit (zxh15) — SCRUM-38

## 1. Executive summary

Over about 31 student turns, the student planned and then directed the build of the AI service endpoint `POST /cases/{case_id}/analyze` (SCRUM-38). The endpoint reads the case through the Case API, retrieves runbooks from the Knowledge service, requests a structured analysis from OpenAI and returns it in the `ai_svc.analyses` shape. The student set the working mode early, asking to plan first and for clarifying questions instead of assumptions. They then made the design decisions themselves after asking for industry practice on 404 vs 422 and 502 vs 503, and for the tradeoffs of `httpx` vs the OpenAI SDK; they chose the SDK over the AI's recommendation. Later the student asked the AI to check its own code for over-engineering, which removed duplicated classes. They also interrupted an AI verification step to argue that the ticket's literal acceptance wording did not fit the team's updated architecture. Environment problems (a port 5432 conflict, an API key placed in a committed example file) were resolved by following the AI's suggested fix. A deleted test file and two open tuning questions (answer length, timeout) were left unanswered when the session ended.

## 2. Curiosity rubric

### (i) Clarification / requests for detail — **2 (substantive)**
- Evidence (S27): "does this matches what is gonna be sotred in datasse or what : ": services/ai/app/schemas.py""
- Evidence (S22): "yes, explain me how async works and how mock data comes if api fails"
- Depth: the student follows up on the AI's code explanation by asking how the response model relates to the database table, and about failure behavior. Both engage the reasoning of the previous answer rather than restarting. The gaps found at S27 (`source_model` length, `generated_at` source) were surfaced by the AI, not by the student's question, so this is not scored as incisive.
- Events (ungraded): 8 (S2, S15, S17 item 5, S21, S22, S26, S27, S28)

### (ii) Challenge / skepticism [PRIORITY] — **3 (incisive)**
- Evidence (S25): "I want to hightlight that "A FastAPI endpoint such as POST /cases/{case_id}/analyze" these acceptance may not be correct, because we are using these updated architecture. … my role is just creating endpoints. it is ruben task scrum 37 to make more changes if needed"
- Evidence (S23): "can you check if the functions is industry standard and not too much code. I want code to be concise and meet the output expectations. every functions or class must be modular. is it the cose?"
- Depth: at S25 the student rejected the AI's tool call and challenged the yardstick the AI was about to verify against. The check was redirected from the ticket's literal wording to the team's architecture document, and scope was assigned to the right owner. At S23 the student asked the AI to audit its own output. The AI then ran a live test, found its duplicated model classes unnecessary and removed them. Both redirected the work.
- Supporting verification evidence: S5–S6 (the student ran `brew services stop postgresql@15` and `lsof -iTCP:5432 -sTCP:LISTEN` themselves); S7 "check i just killed it"; S10 "check if dipesh scrum 22 has covered it." (asked to verify rather than assume a teammate's work covered saving).
- Events (ungraded): 6 (S7, S10, S14, S23, S24, S25)

### (iii) Why / tradeoffs — **3 (incisive)**
- Evidence (S17): "2. 404 , what is industry standard pracise for this tye of error? 3. 502, what is 503? again what is induatry best practise? 4. exaplin me best / down side of httpx & openai sdk"
- Evidence (S18): "4. SDK" (after the AI recommended raw `httpx` in its S16 reply)
- Depth: the student asked for the reasoning and the standards behind each option, not just the steps, and then weighed a real tradeoff to a decision that departed from the AI's recommendation. That decision changed the implementation (new dependency, different client and test approach).
- Events (ungraded): 4 (S8, S17 items 2, 3 and 4)

### (iv) Error-response behavior [PRIORITY] — **1 (surface)**
- Evidence (S4): "give me command to end it: "postgresql@15 was already using port 5432""
- Evidence (S20): "I added key to toot .env"
- Depth: in both episodes the student applied the fix the AI proposed without asking why or for alternatives. In the port episode the student did verify the result (S6, S7). Both were environment/configuration issues with a single clear remedy, which left limited room for probing.
- Episode tally: `Error episodes: 2 (PROBED 0, ACCEPTED 2, LOOPED 0)`
  - Port 5432 conflict (Section 3 item 1; S4–S7): ACCEPTED (followed the suggested stop command, then verified)
  - API key in committed `.env.example` (item 3; S20): ACCEPTED
  - Not tallied, because the student never engaged: item 2 (stack down) and item 4 (empty sources) were handled by the AI with no student turn; item 5 (deleted test file) received no student reply; item 6 is a challenge, not an error.

**Scores: (i) 2 · (ii) 3 · (iii) 3 · (iv) 1** — no composite.
Events (descriptive only): (i) 8 events · (ii) 6 · (iii) 4 · (iv) 2 episodes

## 3. Notes for the grader (neutral)

- **Where curiosity concentrated:**
  - **Design decisions:** status codes, OpenAI client, request body, fallback content.
  - **Scope and acceptance:** S8 choosing between SCRUM-53 and SCRUM-38, S16 narrowing to backend endpoints, S25 the architecture-based acceptance challenge.
  - **The AI's own code:** S23.
- **Working mode set by the student:** S1 "we will only plan for now, no thing implementing now"; S9 "ask clarifying question, do not make any assumption"; S14 "no. we are not going from test first approach." The AI asked before implementing throughout.
- **Where the student worked by approval:**
  - environment setup (S4–S7, S11–S12, branch fast-forward)
  - the start of implementation (S19 "let's start doing")
  - the API-key fix (S20)
- **Open items when the session ended:**
  - The AI asked three times whether to restore the deleted `tests/test_analyze.py` (CLAUDE.md requires endpoint tests); no answer is recorded.
  - The questions on answer length and timeout/retries were also left open.

  These are recorded here as context, not as deficiencies.
- **Self-context:** none provided (optional; no effect).

## 4. AI Sycophancy — No grade impact, for your awareness

- **Flattery or over-praise of the student:** none found. The only positive judgement concerned the model's output quality ("**The answer quality is good.**", AI turn after S20), not the student.
- **AI caving to an incorrect challenge:** none found.
- **AI correctly reversing under a correct challenge (positive):**
  - At S25 the AI accepted the student's point and re-checked against the architecture document ("Agreed: the ticket's wording was written before Dipesh's architecture guide, so the guide should be the measure."). This was consistent with its own earlier S1 reply, which had flagged the same ticket-vs-architecture conflict.
  - At S23 the AI tested its own assumption live and withdrew its code rather than defending it ("So the two duplicate classes I added as a precaution aren't needed.").
- **AI correctly holding its ground (positive):**
  - It kept flagging missing tests against CLAUDE.md after the test file was deleted ("If that was on purpose … the endpoint currently has no tests.").
  - It flagged the committed API key instead of silently proceeding.
  - At S16–S17 it gave a recommendation (`httpx`) but laid out the tradeoffs and left the decision with the student ("Both are fine, so this one is genuinely your call."), then implemented the student's SDK choice.
- **Process-preference compliance (neutral):** at S14 the AI dropped its proposed test-first workflow at the student's request. This was a preference, not a correctness claim, and the AI kept tests in scope.

## 5. Performativity (preliminary)

The questioning looks specific and substantive. The status-code and client-library questions in S17 were tied to concrete pending decisions and were followed by decisions in S18. The S23 and S25 challenges named a concrete criterion (concise, modular code; architecture over ticket wording) and changed the work. A few turns are short requests for explanation (S21, S26, S28) that read as learning the code rather than performing curiosity. This is a preliminary signal, not a definitive judgment of intent.

## 6. CSV score-row

```csv
student_id,student_name,assignment,dim_i,dim_ii,dim_iii,dim_iv,events_i,events_ii,events_iii,err_episodes,probed,accepted,looped,date
zxh15,Diwas Pandit,SCRUM-38,2,3,3,1,8,6,4,2,0,2,0,2026-10-16
```
