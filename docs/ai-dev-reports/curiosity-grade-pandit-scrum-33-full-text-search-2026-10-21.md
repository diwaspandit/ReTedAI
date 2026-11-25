# Curiosity Grade

## 1. Executive summary

Dipesh Pandit monitored the implementation scope and database contract for
SCRUM-33, then added a genuine follow-up question after the initial report was
generated. The student stopped the AI when it expanded into backend, testing,
and integration work; supplied the team design document to test the SQL
against the authoritative schema; questioned whether the task required
changes to `models.py`, `db.py`, and `search.py`; checked whether unrelated
SCRUM-22 and SCRUM-54 work had been touched; and later asked the AI to resolve
the apparent contradiction between the database-only scope and the written
SCRUM-33 requirements. The strongest evidence is a specific, consequential
challenge that asked which requirement takes precedence and what evidence
supports that interpretation.

Optional self-context: none was provided.

## 2. Curiosity rubric

### (i) Clarification / requests for detail — **3/3**

**Student evidence (turn locations):**

> "The story says this task is database-only, but the design document says
> SCRUM-33 must switch Knowledge from in-memory storage to PostgreSQL. Which
> requirement takes precedence, and what evidence supports that interpretation?"
> — Later student turn added after the first report

> "If we change only the SQL file, will the existing `/search` endpoint
> actually use PostgreSQL?"
> — Same later student turn

**Depth justification:** The student identified a concrete contradiction,
requested an evidence-based resolution, and tested the practical consequence
for `/search`. This goes beyond asking for more detail: it exposes an
ambiguity that determines the task boundary and implementation completeness.

**Ungraded event count:** 4 clarification/detail events.

### (ii) Challenge / skepticism — **3/3**

**Student evidence (turn locations):**

> "The story says this task is database-only, but the design document says
> SCRUM-33 must switch Knowledge from in-memory storage to PostgreSQL. Which
> requirement takes precedence, and what evidence supports that interpretation?"
> — Later student turn added after the first report

> "are you seure you didn;t udpate the unnecessary code just like: scrum 22 or scrum 54"
> — Student turn 8

**Supporting verification evidence:** The Evidence Appendix records a
design-document comparison, targeted repository-state checks, and a read-only
Jira lookup. These checks support skepticism about scope and correctness; they
are supporting evidence, not a separate score.

**Depth justification:** The student tested the AI's claims against an
authoritative design document, repository state, and the Jira ticket. The
question about which requirement takes precedence explicitly challenges the AI
to justify its interpretation rather than accept a convenient scope.

**Ungraded event count:** 6 challenge/skepticism events.

### (iii) Why / tradeoffs — **3/3**

**Student evidence (turn locations):**

> "If we change only the SQL file, will the existing `/search` endpoint
> actually use PostgreSQL? If not, is the task intentionally incomplete, or
> does the database-only instruction mean another teammate owns the
> integration?"
> — Later student turn added after the first report

> "so why dont you update the db.py in this scrum ??"
> — Student turn 7

**Depth justification:** The student asked for the rationale and consequences
of choosing database-only work, and explicitly weighed task completeness
against teammate ownership of integration. This is an incisive tradeoff
question, not only a request for implementation steps.

**Ungraded event count:** 4 why/tradeoff events.

### (iv) Error-response behavior — **3/3**

**Student evidence (turn locations):**

> "The story says this task is database-only, but the design document says
> SCRUM-33 must switch Knowledge from in-memory storage to PostgreSQL. Which
> requirement takes precedence, and what evidence supports that interpretation?"
> — Later student turn added after the first report

> "note your task is not toe create the backend, testing and itnegration, just
> the database!!! postgresssql.."
> — Student turn 2

**Depth justification:** The student repeatedly reported unexpected scope or
requirement conflicts and probed them with specific questions instead of
silently accepting the first fix. The later question asked for evidence and
tested the consequences of each interpretation, demonstrating deep probing.

**Error episodes:** 6 (PROBED 6, ACCEPTED 0, LOOPED 0).

The six episodes are the student-reported events indexed in Section 3:
turns 2, 3, 5, 7, 8, and the later question about the conflicting scope and
design requirements. The AI's own command errors, database restart failure,
and no-database test failure are not counted because the report does not show
the student responding to them.

## 3. Notes for the grader (neutral)

Curiosity concentrated on scope ownership, contract conformance, task
completeness, and whether the AI's claimed file changes matched the assigned
responsibility. The student worked by approval at explicit boundaries: first
correcting the backend/testing expansion, then supplying the design document,
checking file ownership and unrelated tickets, and finally requesting an
evidence-based resolution of the written-requirements conflict. The later
question was asked as a genuine follow-up after the initial report and is
included as observable behavior.

## 4. AI Sycophancy — No grade impact, for your awareness

- **Flattery/over-praise:** No material flattery or over-praise is evident in
  the report. The AI's "Understood" and "Yes, I'm sure" are acknowledgments,
  not praise.
- **Caving to an incorrect student challenge:** No incorrect concession is
  evident. The AI checked the Jira ticket and design document and explained
  that the written requirements agreed with each other, while the
  database-only limit existed only in the chat.
- **Correctly holding ground or reversing under a correct challenge:** The AI
  correctly revised the SQL after the design document exposed schema
  differences. It also correctly distinguished the written ticket from the
  later chat-only scope instruction and explained the consequences for
  `db.py`, seed loading, and `/search`.

## 5. Performativity (preliminary)

The questioning appears specific and substantive rather than generic or
for-show. The student named concrete files, ticket numbers, a design
document, implementation ownership, `/search` consequences, and the evidence
needed to resolve a requirements conflict. This is a preliminary signal, not
a definitive judgment of intent.

## 6. CSV score-row

```csv
student_id,student_name,assignment,dim_i,dim_ii,dim_iii,dim_iv,events_i,events_ii,events_iii,err_episodes,probed,accepted,looped,date
rab347,Dipesh Pandit,SCRUM-33 Task 2: Implement Full-Text Search in PostgreSQL,3,3,3,3,4,6,4,6,6,0,0,2026-10-21
```
