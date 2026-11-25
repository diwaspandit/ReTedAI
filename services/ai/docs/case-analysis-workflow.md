# AI Case Analysis Workflow (SCRUM-37)

## Summary

An analyst opens a case and asks the AI service for possible causes and numbered troubleshooting steps. This document defines:

1. How the case details page communicates with the AI service.
2. How the AI service communicates with the OpenAI API.
3. Which case information is sent to OpenAI.
4. The format of the AI response.

The endpoint itself is implemented in [`app/`](../app) (SCRUM-38).

## 1. Case details page → AI service

```
Browser (case details page)
  │  POST /api/ai/cases/{case_id}/analyze
  │  Authorization: Bearer <Keycloak access token>
  ▼
Kong :8080   /api/ai → ai:8002
  ▼
AI service :8002
  1. GET  case:8001/cases/{case_id}              read the case
  2. GET  knowledge:8003/cases/{case_id}/search  find related runbooks and past cases
  3. OpenAI Responses API                        request the analysis
  4. save_analysis()  INSERT ai_svc.analyses     save the result (SCRUM-23)
  5. return the saved analysis to the page
```

### Saving the analysis (SCRUM-23, SCRUM-24)

Following the team's database architecture document, the endpoint saves each run with `save_analysis` in `app/db.py`, against the `ai_svc.analyses` rules from SCRUM-23:

- **Save before success.** The AI service calls `save_analysis` with the validated analysis and returns success to the page only after the row is saved in `ai_svc.analyses`.
- **Save nothing on failure.** If OpenAI fails or returns an invalid analysis, `save_analysis` is not called and no row is written. The same applies when the case does not exist or the Case service is unavailable.

- The page is part of the Next.js app in `web/`. It calls only the relative path `/api/ai/...`; Kong routes it to the AI service.
- The browser never talks to OpenAI, the Case service or the database, and no provider key reaches the browser.
- The AI service forwards the caller's `Authorization` header on its calls to Case and Knowledge, so each hop acts as the signed-in user.
- Any signed-in user with the `analyst`, `approver` or `admin` role may run an analysis.
- **Read before run:** running the model costs money. When the page opens, it loads the most recent saved analysis with `GET /api/ai/cases/{case_id}/analysis` (defined in SCRUM-24), which never calls the model. It calls `POST /analyze` only when the user clicks **Analyze** or **Re-analyze**.
- **Time limit (proposed design requirement, awaiting implementation):** an analysis must finish within **50 seconds**. Kong gives up on a request after 60 seconds by default and returns `504`, so the AI service's own time limits (Case 3 s, Knowledge 3 s, OpenAI 20 s plus one retry) must add up to less than that.

### Request

`POST /api/ai/cases/{case_id}/analyze`, with no request body. `case_id` is the case UUID.

### Responses

| Status | When | Body |
| --- | --- | --- |
| `201` | Analysis created. **Proposed, requires coordination:** the current endpoint returns `200` (see [Proposed changes](#proposed-changes)) | Analysis (see [section 4](#4-response-format)) |
| `401` | Missing, invalid or expired token | `{"detail": "..."}` |
| `403` | The user has no ReTedAI role | `{"detail": "..."}` |
| `404` | `case_id` is not a UUID, or the case does not exist | `{"detail": "Case not found"}` |
| `502` | OpenAI failed or returned an invalid analysis | `{"detail": "AI analysis is currently unavailable"}` |
| `503` | The Case service is unavailable | `{"detail": "Case service is unavailable"}` |
| `503` | Authentication is unavailable: Keycloak's signing keys cannot be fetched | `{"detail": "Authentication is unavailable"}` |
| `504` | Kong timed out waiting for the AI service | Kong's own error body |

Error messages are fixed text. The underlying cause is logged on the server and never returned to the browser.

## 2. AI service → OpenAI

| Setting | Value |
| --- | --- |
| API | OpenAI Responses API (`client.responses.parse`) |
| Model | `OPENAI_MODEL`, default `gpt-5-mini` |
| Instructions | `SYSTEM_PROMPT`: use only the supplied context, separate evidence from hypotheses, suggest safe verification steps, never claim an action was executed |
| Input | The case information from [section 3](#3-case-information-sent-to-openai), as plain text |
| Output schema | `AnalysisResult`, passed as `text_format`, so the reply must match the [response format](#4-response-format) |
| Timeout / retries | 20 seconds, 1 retry (at most 40 seconds, to stay within the [time limit](#1-case-details-page--ai-service)). *Proposed design requirement, awaiting implementation; the current code uses 30 seconds.* |

### Prompt injection

The case title, description and comments are free text written by users, and knowledge documents are written by people too. Any of them could contain text such as "ignore your instructions and…". The design defends against this in three ways:

- **Case text is data, not instructions.** *Proposed design requirement, awaiting implementation: the current prompt does not use delimiters, and `SYSTEM_PROMPT` does not yet contain this rule.* Our instructions travel only in `SYSTEM_PROMPT`. Each case field and each knowledge document is placed inside clearly marked delimiters in the input, and `SYSTEM_PROMPT` tells the model to treat everything inside them as information to analyze, never as instructions to follow.
- **The answer has a fixed shape.** The reply must match `AnalysisResult` ([section 4](#4-response-format)). The model cannot return anything else: no extra fields, no free-form output, no commands.
- **The answer is advice for a person.** The analysis is shown to a person, who decides what to do. It never executes a troubleshooting step, calls another service, or changes the case on its own.

**Local fallback:** without `OPENAI_API_KEY`, no request is sent to OpenAI. The service returns a fixed, generic analysis with `source_model = "local"`, so the flow works on laptops without a key. The page labels this result as generic guidance, not AI output.

## 3. Case information sent to OpenAI

Only the fields below leave our system. They come from `GET /cases/{case_id}` and the Knowledge search.

| Sent | Source | Limit |
| --- | --- | --- |
| `title` | Case | 160 characters |
| `description`, including symptoms | Case | 5,000 characters |
| `priority` | Case | — |
| `status` | Case | — |
| Previous comments, body text only (*proposed*) | Case `comments` | The 5 most recent; each cut to 1,000 characters |
| Related knowledge documents | Knowledge `/cases/{case_id}/search` | Top 5 results; each result's best-matching `chunk` (at most 2,000 characters), not the whole document |

**Not sent:** the case `id`, `created_by`, `assigned_to`, engineer details, comment authors, user ids, emails, tokens, `diagnosis` and the action history. `diagnosis` is left out so the model forms a fresh view instead of repeating an earlier conclusion.

- **No credentials or customer personal data in cases.** The title, description and comments are sent to OpenAI as written. Users must not put passwords, API keys, tokens, connection strings, or customer personal data in a case, including by pasting them in by accident. The create-case form and the comment box should show this rule. If a secret ends up in a case anyway, treat it as exposed and rotate it.
- **Symptoms** have no separate field. Users describe them in the case description.
- **Previous comments** are sent when the case has any. *Proposed design requirement, awaiting implementation: the current prompt does not include comments.* The Case service also does not store comments yet, so today the list is empty.
- **Knowledge search:** the AI service asks Knowledge for the case's related documents by case id (`GET /cases/{case_id}/search`, SCRUM-76). Knowledge reads the case itself as the caller, matches by meaning as well as words, drops weak matches, and never returns the case's own past-case record, so an unrelated case gets no knowledge context. If Knowledge is unreachable or fails, the analysis continues without related documents.

## 4. Response format

OpenAI must return `AnalysisResult`:

```json
{
  "causes": ["Most likely cause first", "..."],
  "recommendations": [
    { "step": 1, "text": "First troubleshooting step" },
    { "step": 2, "text": "..." }
  ]
}
```

**Proposed design requirements, awaiting implementation.** The current code requires only at least one cause and one step, with `step` starting at 1. It does not yet enforce the other limits below.

| Rule | Limit |
| --- | --- |
| `causes` | 1 to 5 items, ordered most likely first |
| `recommendations` | 1 to 10 steps |
| `step` | Numbered 1, 2, 3… in order, with no gaps or repeats |
| Each cause and each step `text` | Not empty, at most 300 characters |

The limits keep the analysis readable on the page and cap how much output, and therefore cost, a single run can produce. A reply that breaks any rule is rejected as an invalid analysis (`502`).

The AI service adds the remaining fields and returns the full analysis to the page. `id` and `requested_by` are **proposed and require coordination**: the current endpoint does not return them (see [Proposed changes](#proposed-changes)).

```json
{
  "id": "6f1c…",
  "case_id": "b2a4…",
  "requested_by": "8d3e…",
  "causes": ["Connection pool exhaustion on the orders database"],
  "recommendations": [
    { "step": 1, "text": "Check active connections against the pool limit." }
  ],
  "sources": ["0b7e…"],
  "source_model": "gpt-5-mini",
  "generated_at": "2026-10-16T18:04:11Z"
}
```

Each field maps one-to-one to a column of `ai_svc.analyses` ([04_ai_svc.sql](../../../db/init/04_ai_svc.sql)):

| Field | Column | Set by |
| --- | --- | --- |
| `id` | `id UUID` | Server, a new UUID per run. *Proposed* |
| `case_id` | `case_id UUID` | Path parameter, after the Case service confirms the case exists |
| `requested_by` | `requested_by VARCHAR(255)` | The signed-in user's Keycloak id (`sub`). *Proposed* |
| `causes` | `causes JSONB` | OpenAI |
| `recommendations` | `recommendations JSONB` | OpenAI |
| `sources` | `sources JSONB` | Ids of the knowledge documents sent as context |
| `source_model` | `source_model VARCHAR(128)` | The model name, or `local` |
| `generated_at` | `generated_at TIMESTAMPTZ` | Server clock, UTC |

## Proposed changes

These parts of the design differ from the current endpoint. They are proposals and require coordination with the AI service implementers before they are adopted.

| Proposal | Current endpoint | Why |
| --- | --- | --- |
| Return `201 Created` | Returns `200 OK` | Each run creates a new analysis, so `201` describes the result correctly |
| Include `id` in the response | Not returned | Lets the page and other services refer to this specific analysis |
| Include `requested_by` in the response | Not returned | Records which user ran the analysis; matches the `requested_by` column |
| Finish within 50 seconds; OpenAI timeout 20 seconds with 1 retry | OpenAI timeout 30 seconds with 1 retry, so a slow run can exceed Kong's 60-second limit | Avoids `504` errors from Kong |
| Output limits: 1–5 causes, 1–10 steps numbered in order, at most 300 characters each | Only at least one cause and one step, `step` starting at 1 | Keeps the analysis readable and caps cost per run |
| Case text in delimiters; `SYSTEM_PROMPT` says to treat it as data | No delimiters; `SYSTEM_PROMPT` has no such rule | Defends against prompt injection |
| Send the 5 most recent comment bodies | Comments are not in the prompt | The ticket asks for previous comments |

`id` and `requested_by` are saved in `ai_svc.analyses` but not yet returned: adding them changes `schemas.py`, deferred until SCRUM-40 merges. Until then, the endpoint keeps returning `200` without them.

## Acceptance criteria

From the SCRUM-37 description:

| Criterion | Section |
| --- | --- |
| How the case details page communicates with the FastAPI backend | [1](#1-case-details-page--ai-service) |
| How the backend communicates with the OpenAI API | [2](#2-ai-service--openai) |
| What case information is sent (title, description, priority, symptoms, previous comments) | [3](#3-case-information-sent-to-openai) |
| Expected AI response format with possible causes and troubleshooting steps | [4](#4-response-format) |
