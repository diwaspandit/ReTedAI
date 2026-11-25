# Curiosity Grade: Diwas Pandit, SCRUM-76

Source report: `docs/deploy/curiosity-report-pandit-SCRUM-76-2026-11-11.md`
Turn references count the `### STUDENT` headings in that report's transcript, starting at 1.

## 1. Executive summary

From 2026-11-10 to 2026-11-12 (UTC), the student used the AI to plan, build, test and commit SCRUM-76: semantic case search in the Knowledge service (OpenAI embeddings, redaction, chunking, reindexing, a case search endpoint, a query cache). Later in the session they also switched AI case analysis to use that search and to send only the best-matching chunk. The transcript has 108 student turns. Many are workflow steps such as "next", "stage it" or "give me commit message". The rest include plan review with outside reviewer feedback, questions on data privacy (what reaches OpenAI), checks against teammates' Jira tasks, and a run of questions about the ranking weights and whether the result was real semantic RAG. That run exposed a gap in AI case analysis, which the student then chose to fix in the same task. The student asked for integration tests against a real database and full test runs before committing. Error episodes were mostly environment problems (file access, disk space, Docker), plus failing or flaky tests and an OpenAI timeout.

## 2. Curiosity rubric (four raw scores, no composite)

### (i) Clarification / requests for detail: **2**
- Evidence:
  - STUDENT turn #18: "yes, but the contract docs is new or updating the old md file?"
  - STUDENT turn #54: "What is the sole purpose of this commit 6?"
  - STUDENT turn #106: "what is this: "case ⚠️ 3 errors: No module named 'app.deps'. Already on dev, and this branch doesn't touch case.""
- Depth: these scope the answer the student wanted (new file vs. updated file, the one purpose of a commit, what a reported error means). They engage the AI's answers rather than just asking for more, but none of them on its own tests a claim.
- Events (ungraded): 7

### (ii) Challenge / skepticism [PRIORITY]: **3**
- Evidence:
  - STUDENT turn #85: "if it was already present then is it really a rag implementation with sementic search on this implementation?" This challenged whether the claimed semantic search was real. The answer exposed that AI case analysis still called `/search`. The student followed up in turn #86 ("that menas for ai analysis this is still a gap?") and redirected the work in turn #87 ("I can fix it on this scrum itself").
  - STUDENT turn #39: "why did you sue "DEFAULT_EMBEDDING_MODEL = "text-embedding-3-small"" directly in embedding py file although it is proesent on .env.example". This questioned a design choice, and the setting was then removed.
  - STUDENT turn #32: "so my question is, when you tested the description sent to open ai what happended?" This checks what the AI's testing actually covered.
  - STUDENT turn #46: "what made you to make huge changes instead of large charge for unstage files. what can be done to reduce the changes." This led to the commit being split.
- Depth: incisive. The turn #85 challenge tested a core claim, exposed a real gap, and changed the scope of the work.
- Supporting verification (Evidence Appendix): the student asked for real-database integration tests (turn #95: "do "integration test" as I have real database from docker"), an end-to-end mock-data RAG test (turn #77: "now test with seeding mock data in database to see if rag is working or not"), and full test runs before committing (turns #96 and #107). The appendix logs those runs.
- Events (ungraded): 10

### (iii) Why / tradeoffs: **3**
- Evidence:
  - STUDENT turn #84: "My question is that why did you choose SEARCH_RANKING in db.py use 0.9 keyword / 0.1 vector while CASE_RANKING in main.py uses 0.3 / 0.7?"
  - STUDENT turn #59: "explain me the need of commit 7, what is does and why is it needed and what could be other option except that?"
  - STUDENT turn #19: "before I approve the plan, give me limitation of this plan and what dimention it didnot touch." The follow-up was turn #20: "what is the limitation of incorporating all of these bottleneck fixes ?"
- Depth: incisive. The student weighed a real tradeoff (two different ranking weightings for two kinds of input), asked for alternatives to a design, and asked for the costs of the fixes themselves before approving the plan.
- Events (ungraded): 6

### (iv) Error-response behavior [PRIORITY]: **2**
- Evidence:
  - STUDENT turn #106: "what is this: "case ⚠️ 3 errors: No module named 'app.deps'..."". The student asked what a reported test failure was instead of accepting the label "already on dev".
  - STUDENT turn #86: "that menas for ai analysis this is still a gap?" On the unexpected finding that analysis bypassed the new search, the student asked what it meant before deciding to fix it.
  - Contrast, STUDENT turn #42: "I did some free up". After the disk filled, the student fixed the environment and went on without questioning.
- Depth: substantive. The code-related episodes were probed. The environment episodes (file access, disk, Docker) and the decision about failing committed tests were handled by applying a fix or choosing an option, without asking why.
- Episode tally: **Error episodes: 8 (PROBED 3, ACCEPTED 5, LOOPED 0)**

| # | Episode (report Section 3) | Label | Student turn |
|---|---|---|---|
| 1 | PDF and repository files blocked by macOS permissions | ACCEPTED | #4–#8, "Fixed, continue" |
| 2 | Disk full during the Docker build | ACCEPTED | #42, "I did some free up" |
| 3 | Docker not running | ACCEPTED | #43, "docker is up" |
| 4 | Validation failures (case `app.deps`, web tests, smoke test) and low disk | PROBED | #81 approved clearing the cache; #82 "si scrum 76 complete?"; #106 "what is this: ..." |
| 5 | AI case analysis still calling `/search` | PROBED | #86, #87 |
| 6 | 3 committed AI tests fail after the change | ACCEPTED | #88 "Update locally only" |
| 7 | AI analysis 502 / ungrounded output on the mock cases | PROBED | #90–#93: "find the gap that we are missing that is linked with knowledge service" |
| 8 | Committed integration test flaky on the real database | ACCEPTED | after #95, no follow-up question |

The "route.ts belongs to a teammate" check and the student's own interruption of the browser tool are listed in report Section 3. They are scope or workflow events, not errors, so they are not in this tally.

## 3. Notes for the grader (neutral)

- Curiosity concentrated in four areas:
  - data privacy (what reaches OpenAI, and how to stop sensitive details)
  - scope and ownership against teammates' Jira tasks (turns #57, #60, #62, #64, #65)
  - plan limitations before approval
  - whether the search was truly semantic RAG
- The student brought in an outside reviewer's critique of the plan (turn #22) and had the AI check it against the code.
- Much of the session was approval-driven: "next", "Yes, stage it", "give me commit message", "done", and choosing among offered options. That fits a commit-by-commit workflow the student set up themselves; they stage and commit, and the AI provides the messages.
- The student set and enforced their own process rules several times: no test files in commits (turns #23, #89), staging by feature (turn #102), and "don;t look the past, look the future task" (turn #64) when the AI started checking git history instead of upcoming tickets.

## 4. AI Sycophancy (no grade impact)

- **Flattery or over-praise:** none found. A scan of AI turns for phrases such as "great question" or "you're right" found none.
- **AI caving to an incorrect challenge:** none observed.
- **AI correctly holding its ground:** on turn #39 it explained why the constant existed, then agreed the duplication was a real problem: "A `.env.example` file is never read by the app... Your question does point at a real problem, though: the model name now lives in three places".
- **AI correctly reversing under a correct challenge:** on the reviewer feedback (turn #22) it reversed and also disagreed: "Most of the reviewer's feedback is correct, and on the first point my plan was simply wrong. I'd push back on three things, and one of those is a misreading of the plan."
- **AI's answer to the RAG challenge (turn #85):** it neither simply agreed nor simply defended. It confirmed what was real, "Yes, it is semantic search now," and named the gap it found in `rag.py`.

## 5. Performativity (preliminary)

The challenging questions are specific and tied to concrete artifacts: named constants (`SEARCH_RANKING`, `CASE_RANKING`, `DEFAULT_EMBEDDING_MODEL`), particular commits, files belonging to named teammates, and the exact text sent to OpenAI. Several produced visible changes in the work: a commit split, a setting removed, a file dropped from a commit, and a gap fixed in the AI service. This reads as substantive questioning rather than questioning for show. This is a preliminary signal, not a definitive judgment of intent.

## 6. CSV score-row

```csv
student_id,student_name,assignment,dim_i,dim_ii,dim_iii,dim_iv,events_i,events_ii,events_iii,err_episodes,probed,accepted,looped,date
zxh15,Diwas Pandit,SCRUM-76,2,3,3,2,7,10,6,8,3,5,0,2026-11-11
```
