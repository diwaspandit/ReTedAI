# Sprint 2 Contributions: Dipesh Pandit

**Sprint:** SCRUM Sprint 2 · **Oct 14 – Oct 30, 2026** · **Demo branch:** `ai` · **4 of 4 tasks Done, 12 story points**

## What I contributed

The PostgreSQL data layer for all three Sprint 2 user stories. Every schema landed before the service code that reads it.

- [db/init/04_ai_svc.sql](../../db/init/04_ai_svc.sql) — `ai_svc.analyses` table, JSONB check constraints, and triggers that set `generated_at` server-side and reject any `UPDATE`, so saved analyses are immutable history.
- [db/init/05_knowledge_svc.sql](../../db/init/05_knowledge_svc.sql) — `documents` and `chunks`. A generated `TSVECTOR` column weights titles above body text, with a GIN index; `chunks` holds the pgvector column for hybrid search.
- [db/keycloak/retedai-realm.json](../../db/keycloak/retedai-realm.json) + [db/init/00_databases.sql](../../db/init/00_databases.sql) — the `retedai` realm (3 roles, 3 users, `retedai-web` client) as importable config, and Keycloak's own database.
- [docker-compose.yml](../../docker-compose.yml) + [.env.example](../../.env.example) — the `keycloak` service with health check and issuer pinning, and the `ai` service's `DATABASE_URL`.

## Jira tasks → commits → pull requests

| Jira ID | Title | Branch | Commits | Pull request |
| --- | --- | --- | --- | --- |
| [SCRUM-22](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-22) | Task 1: Design AI Analysis Schema Linked to Case | [`SCRUM-22-task--1-design-ai-analysis-sche`](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-22-task--1-design-ai-analysis-sche) | [`fd8e318`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/fd8e3183149659d9746d9a1e28dd1d3241ff4fb1) schema · [`91892d2`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/91892d287cf7c35b5e35eeb6d29f90be8d019adc) reports · [`150046c`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/150046c9289d289a1072b09229df7c8efcb6e939) merge | [#27](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/27) |
| [SCRUM-23](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-23) | Task 2: Persist Analysis on Save with Case Link and Timestamp | [`SCRUM-23-task--2-persist-analysis-on-sav`](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-23-task--2-persist-analysis-on-sav) | [`6c80732`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/6c807325177b284eb3c1bea624bcd229546459fa) constraints · [`9c5754d`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/9c5754d01a1b61b006742c40e6b55840e64bd504) reports | [#38](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/38) |
| [SCRUM-33](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-33) | Task 2: Implement Full-Text Search Endpoint in PostgreSQL | [`SCRUM-33-task--2-implement-full-text-sea`](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-33-task--2-implement-full-text-sea) | [`560bba4`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/560bba4ad8512f4075e0838ea2e7c92b4b06a48c) schema · [`9903e5c`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/9903e5c683e063a7b3fe49d94734b08e4f32a17d) reports | [#37](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/37) |
| [SCRUM-54](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-54) | Task 3: Keycloak Configuration & User Setup | [`SCRUM-54-task-3-keycloak-configuration-u`](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-54-task-3-keycloak-configuration-u) | [`93aadc3`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/93aadc31e37ca6ed522c6fe07426f15b3c8765c9) config · [`763053f`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/763053f9fd1003771c7086e1e754f173346a1408) reports | [#28](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/28) |

PRs [#37](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/37), [#38](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/38) and [#28](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/28) were each approved by Diwas Pandit and merged into `ai`.

## Exception: SCRUM-22 was merged by direct squash, not through a pull request

**All four of my tasks are merged into the demo branch `ai`.** SCRUM-23, SCRUM-33 and SCRUM-54 each went through a pull request. SCRUM-22 reached `ai` a different way: its commits were squashed directly onto the branch as [`150046c`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/150046c9289d289a1072b09229df7c8efcb6e939) on 2026-10-14. The schema it added is live on `origin/ai` today in [db/init/04_ai_svc.sql](../../db/init/04_ai_svc.sql).

[PR #27](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/27) was opened for the task, from `SCRUM-22-task--1-design-ai-analysis-sche` into `ai`, but was closed without merging about a minute later, so Bitbucket still records it as declined. SCRUM-23 then modified the same file and was reviewed and merged through [PR #38](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/38), so `ai_svc` did receive review before the sprint closed.

## Commit structure

Each task is one commit of SQL or infrastructure plus one commit of AI-development reports — no commit mixes schema with documentation. Commits are ordered so a schema always precedes the code that depends on it:

| My schema change | Dependent work it unblocked |
| --- | --- |
| Oct 14 — SCRUM-22 `ai_svc.analyses` | Oct 16 — SCRUM-38 AI analysis endpoint (Diwas) |
| Oct 16 — SCRUM-54 Keycloak DB + realm | Oct 17 — SCRUM-53 auth middleware (Diwas) |
| Oct 21 — SCRUM-33 `knowledge_svc` tables | Oct 27 — SCRUM-34 relevance ranking (Diwas) |
| Oct 22 — SCRUM-23 constraints + triggers | Oct 25 — SCRUM-24 retrieval endpoint (Diwas) |

## Repository structure

My work is confined to [db/](../../db/): `db/init/` for schema scripts (numbered in execution order) and `db/keycloak/` for realm configuration. Service code lives in `services/`, the frontend in `web/`, the gateway in `gateway/`, docs in `docs/`, and scripts in `scripts/`.

## Demo branch

`ai` is the single demoed branch. All five members' Sprint 2 work merged there through PRs #28–#49, and it also carries the Sprint 1 release; `dev` still sits at Sprint 1. Promoting `ai` → `dev` → `main` is the first Sprint 3 item.

## Workload comparison

Sprint 2 carried 58 story points across five members, four tasks each: **Dipesh 12**, Ruben 12, Smith 12, Diwas 11, Widyane 11 — level with the highest on the team.

All of my work was committed inside the sprint window. My four schema/infrastructure commits are dated Oct 14, 15, 21 and 21, their reports the same days, and all four merges landed Oct 14–22 — the sprint closed Oct 30, so none of this was done between sprint end and the demo.

## Verification

`docker compose config --quiet` passes on `ai`, all four tasks are Done in Jira, and all four files I own are unmodified since my commits.

## Note on scope

The Sprint 1 README listed my Sprint 2 plan as the AI and knowledge *FastAPI endpoints*. At planning those were reassigned to Diwas Pandit (SCRUM-38, 24, 34) and I took the data layer beneath them; task count and story points were unchanged.

## Next steps (Sprint 3)

- **Automation** — `automation_svc` is an empty schema with no tables. Add a reviewable action whitelist table and an append-only execution audit trail (reusing the SCRUM-23 timestamp and reject-update triggers), plus a `case_svc.outbox` written in the same transaction as the case change so events publish to RabbitMQ reliably. Execution stays deny-by-default.
- **Cloud hosting** — `db/init/*.sql` only runs on an empty volume, so a hosted database would never pick up a schema change. Introduce versioned migrations (Alembic), move to managed PostgreSQL with pgvector, replace the `start-dev` Keycloak seam with production mode and TLS, and give each service its own database user with secret-store credentials.
- **RAG** — replace the placeholder `vector(16)` with a real embedding model's dimension, add an HNSW index, build chunking and a backfill, merge keyword rank with vector distance into one hybrid ordering behind the existing `allowed_roles` filter, and persist retrieved chunk IDs into `ai_svc.analyses.sources` so each recommendation is traceable.
- **Hygiene** — promote `ai` → `dev` → `main`, move the stray root-level `curiosity-*-pandit-SCRUM-23-*.md` files into `docs/ai-dev-reports/`, and bring the Sprint 1 reports from the unmerged `Sprint-1-Report` branch onto the demo branch.
