# Sprint 2 Contributions: Diwas Pandit

**Sprint:** SCRUM Sprint 2 · **Oct 14 – Oct 30, 2026** · **Demo branch:** `ai` · **4 of 4 tasks Done, 11 story points**

## What I contributed

The backend services for all three Sprint 2 user stories: the AI case-analysis endpoint, Keycloak token authentication across every service, saving and retrieving analyses, and PostgreSQL-backed knowledge search with relevance ranking.

- [services/ai/app/main.py](../../services/ai/app/main.py), [llm.py](../../services/ai/app/llm.py), [prompts.py](../../services/ai/app/prompts.py), [rag.py](../../services/ai/app/rag.py), [schemas.py](../../services/ai/app/schemas.py), [case_client.py](../../services/ai/app/case_client.py): `POST /cases/{case_id}/analyze`. It reads the case through the Case service API, combines it with matched knowledge context, asks OpenAI for structured output, and returns ranked causes plus numbered remediation steps.
- [services/auth/app/auth.py](../../services/auth/app/auth.py): the shared Keycloak verifier. It checks RS256 signatures against cached JWKS and validates `iss`, `aud`, `exp`, `sub`, `typ` and `azp`. It also exposes `get_current_user` and `require_roles`. I copied it unchanged into [case](../../services/case/app/auth.py), [ai](../../services/ai/app/auth.py) and [knowledge](../../services/knowledge/app/auth.py), removed the dev-token endpoints and the `x-user-id` header trust, and stopped [gateway/kong.yml](../../gateway/kong.yml) from injecting a demo user.
- [services/ai/app/db.py](../../services/ai/app/db.py): an async connection pool and `save_analysis`. Every successful analysis is written to `ai_svc.analyses` with the caller's Keycloak id. The new `GET /cases/{case_id}/analysis` endpoint returns the newest saved analysis for a case without calling the model.
- [services/knowledge/app/db.py](../../services/knowledge/app/db.py), [search.py](../../services/knowledge/app/search.py): replaced the in-memory knowledge repository with a pooled psycopg store. Search is scored as 0.9 × `ts_rank_cd` + 0.1 × best chunk similarity. Ties go to runbooks, then past cases, then the newest document. Results are filtered by caller role and return a `<mark>`-highlighted snippet.
- [docs/api-contracts.md](../api-contracts.md) and [services/ai/docs/case-analysis-workflow.md](../../services/ai/docs/case-analysis-workflow.md): the endpoint contracts for all of the above.

## Jira tasks → commits → pull requests

| Jira ID | Title | Branch | Commits | Pull request |
| --- | --- | --- | --- | --- |
| [SCRUM-38](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-38) | Task 2: Implement the Backend AI Analysis Endpoint | [`SCRUM-38-task-2-implement-the-backend-ai`](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-38-task-2-implement-the-backend-ai) | [`e480bc4`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/e480bc4ab871f24457f41d7ce56ec9cc437cafa6) env · [`30fbb38`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/30fbb382364b2c17fac58284cc0ad29df6750d4f) SDK · [`8a850ab`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/8a850ab343b9e64e6e303afa26ecc8425812af47) models · [`f905c2c`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/f905c2cae3b65f19b19d4e5cd9311f0569e13c2a) case client · [`d20c16c`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/d20c16ca1860fe75418bf475d9bf9d21c72cd06e) prompt · [`ee49196`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/ee49196416968326a88b93c163f74b10ee2876f0) OpenAI call · [`7504d6d`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/7504d6d4f3ec42f5ea7732968834ef3027ac211a) orchestration · [`9aa8cbd`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/9aa8cbdc970423afc26813c8508a932771320506) endpoint · [`3866fcd`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/3866fcd0da95574df61ac8921825c4346ed059d0) reports · merged as [`4555082`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/4555082309b5531f9f8fc90ff3a907e2b3ea7dda) | [#29](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/29) |
| [SCRUM-53](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-53) | Task 2: Backend Authentication Middleware & Protected APIs | [`SCRUM-53-task-2-backend-authentication-m`](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-53-task-2-backend-authentication-m) | [`d3fe434`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/d3fe4340c90de60cf349d95b8867c08941cd8a78) auth · [`938be21`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/938be2113e81e8b135bde83133cbb31697710c3b) case · [`135b71f`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/135b71f70db271c30338b5a1be4d7274a95c35fd) knowledge · [`70b0d18`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/70b0d1822d28ad35bf676f7c1c4b886341ee7d9f) ai · [`7445a54`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/7445a5496bb5fa29fc410e5e4d3ccd4a4c4e05ab) gateway · [`aa8588e`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/aa8588edf3e605e16facac62c4c27ae28e4316c4) docs · [`737b07e`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/737b07e2a89620b286c8beec2f5b49246b491428) reports · merged as [`5ea084f`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/5ea084f50862c30d13914f1d99f75785eb6c6c59) | [#30](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/30) |
| [SCRUM-24](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-24) | Task 3: Implement Retrieval Endpoint Scoped to One Case | [`SCRUM-24-task--3-implement-retrieval-end`](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-24-task--3-implement-retrieval-end) | [`3f68478`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/3f684780c99460b3dbc6f229dadd0744b41189f5) save · [`9992e39`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/9992e390ec50b1855360872fd8e297045931b220) retrieve · [`8b88b92`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/8b88b92bcffa341e070e6b7444d4a552f7c471fa) contract · [`2f99264`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/2f99264766de516d2409db7dd719de2c205dea52) repo docs · [`60f7a05`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/60f7a0562e48d9b447121e18ebbb701501c4cd76) reports · merged as [`0351b67`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/0351b67ef52070b33d897bc8bd2a5ac299372959) | [#40](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/40) |
| [SCRUM-34](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-34) | Task 3: Implement Relevance Ranking and Keyword-Highlighted Snippets | [`SCRUM-34-task--3-implement-relevance-ran`](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-34-task--3-implement-relevance-ran) | [`6caaeb4`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/6caaeb40b06a022c07ee5b906459fb7ada90abd3) pool · [`819c782`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/819c782a46e8265d0ef0bad44182d899ab64190c) store · [`042545a`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/042545a4c74f88e5b6b67d25addbf5807613d719) ranking · [`0a243ec`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/0a243ecf786769946a324eccb33d3dee337a2fdf) seed · [`f7aff17`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/f7aff17c3b05c8e4ee898a9f30d014cfa16de0d6) contract · [`ecf2944`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/ecf294467183d3b5a1db8038ab3ea5c7902f5452) reports · merged as [`c03f029`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/c03f029f9cea2a798ddf8ef2fe0d6c9097e0b121) | [#43](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/43) |

All four pull requests were squash-merged into the demo branch `ai` (Oct 16, 17, 25 and 27). The task branches are kept on Bitbucket, so every individual commit linked above can still be opened. There are no exceptions: every task went through a branch, commits, a PR, and a merge into `ai`.

## Commit structure

Each commit has one responsibility, and commits are ordered so that an implementation always lands before the code that calls it.

| Task | Order and responsibility |
| --- | --- |
| SCRUM-38 | config → dependency → response models → Case service client → prompt → OpenAI call → orchestration that uses them → HTTP endpoint that exposes it → reports |
| SCRUM-53 | the shared verifier in `auth` first, then one commit per consuming service (case, knowledge, ai), then the gateway change that stops injecting a demo user once every service checks tokens, then docs and reports |
| SCRUM-24 | the save path → the read endpoint that returns saved rows → API contract → repo docs → reports |
| SCRUM-34 | database driver/pool → persisted store → ranking query on that store → seed data tagged for the tie-break → contract → reports |

Code, documentation and AI-development reports are never mixed in the same commit.

My tasks also depend on teammates' work in the right order. Each one started after the schema or config it needed had merged:

| Prerequisite (teammate) | My task that used it |
| --- | --- |
| Oct 14: SCRUM-22 `ai_svc.analyses` schema (Dipesh) | Oct 16: SCRUM-38 response models mirror its columns |
| Oct 16: SCRUM-54 Keycloak realm (Dipesh) | Oct 17: SCRUM-53 token verification |
| Oct 22: SCRUM-23 analysis constraints and triggers (Dipesh) | Oct 25: SCRUM-24 saves and reads analyses |
| Oct 21: SCRUM-33 `knowledge_svc` tables (Dipesh) | Oct 27: SCRUM-34 ranking queries them |

## Repository structure

My work stays inside the components that own it: `services/ai/`, `services/auth/`, `services/case/` and `services/knowledge/` for service code, `gateway/` for routing, `db/seed/` for seed data, `docs/` and `services/ai/docs/` for contracts, and [docs/ai-dev-reports/](../ai-dev-reports/) for the AI-development report and grade that go with each task. Services talk to each other only over HTTP. For example, the AI service reads cases through the Case service API and never queries `case_svc` directly.

## Demo branch

`ai` is the single demoed branch, and all four of my tasks are on it.

## Workload comparison

Sprint 2 carried 58 story points across five members, four tasks each: Dipesh 12, Ruben 12, Smith 12, **Diwas 11**, Widyane 11. My total is within one point of the highest on the team.

All four tasks were committed and merged within the sprint window (Oct 16 – Oct 27, sprint closed Oct 30).

## Next steps (Sprint 3)

- **Semantic search with OpenAI embeddings.** Replace the placeholder 16-dimension local embedding in `knowledge_svc.chunks` with OpenAI embedding API vectors. This means resizing the `vector` column, adding a vector index and backfilling existing chunks, so the vector half of the hybrid ranking becomes meaningful.
- **Redis.** Add a Redis service to Compose and use it as a cache, for example for repeated knowledge searches and verified-token lookups, to reduce load on PostgreSQL and Keycloak.
- **RabbitMQ service.** Replace the case service's log-only event emitter with real RabbitMQ publishing, so case changes become events that other services can consume.
- **Automation service.** Build on the deny-by-default whitelist in `services/automation/`. Consume case events from RabbitMQ, run only whitelisted actions with validated targets, and keep an audit record for every execution.
