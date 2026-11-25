# reTedAI AI repository guide

Read this file before editing, running, testing, committing, or proposing changes.

## Repository model

- `gateway/kong.yml` is the production-like public routing boundary. Kong runs DB-less and exposes the application on port 8080.
- `web/` is a Next.js 16 TypeScript App Router application. Its `app/api/` route handlers are a direct-port development fallback, not the primary Compose gateway.
- `services/auth/` owns `GET /auth/me`. There are no development tokens or authentication bypasses.
- `shared/` holds infrastructure every service must apply identically, currently the Keycloak token verifier `shared/auth.py`. It replaces the four copies of `app/auth.py` that had to be kept in step by hand, so one change cannot leave two services disagreeing about who a caller is. It is not a home for domain code: a service's own state, repositories and schemas stay in that service, and importing it is not importing another service. A change here affects every service, so treat it as an `auth` area change and say so in the PR.
- Because `shared/` sits outside each service directory, the Python services build with the repository root as their Docker context (`context: .` plus an explicit `dockerfile:`), one `.dockerignore` at the root covers them, and each `pytest.ini` carries `pythonpath = . ../..` so a suite run from its own directory resolves both `app` and `shared`. A host-based `uvicorn` run needs `PYTHONPATH` set to the repository root for the same reason.
- `services/case/` owns case state, comments, actions, and approval.
- `services/ai/` owns retrieval orchestration, prompts, Anthropic/OpenAI calls, and saved analyses in its own `ai_svc` schema.
- `services/knowledge/` owns documents, chunks, embeddings, and hybrid search.
- `db/` owns PostgreSQL schemas, pgvector initialization, and demo seed data.
- `docker-compose.yml` is the supported full-stack local entry point.

Services must communicate over HTTP or events. Never import one service's Python package from another service.

## Documentation map

- Frontend tests: [`web/tests/`](web/tests/)
- Architecture: [`docs/architecture.md`](docs/architecture.md)
- Development guides: [`docs/development/`](docs/development/)
- Testing instructions: [`docs/testing.md`](docs/testing.md)
- Development reports: [`docs/ai-dev-reports/`](docs/ai-dev-reports/)
- Sprint reports: [`docs/SprintsReports/`](docs/SprintsReports/)

## Safety and current seams

The repositories in `auth`, `case`, and `knowledge' are in-memory development implementations even though PostgreSQL is provisioned. Preserve their interfaces when adding persistence. The case event emitter logs an envelope.

Never commit secrets, `.env`, `.venv`, `node_modules`, `.next`, caches, coverage, or provider responses containing sensitive data.

## Run the full stack

Before seeding, securely set `SEED_ACCESS_TOKEN` to a valid Keycloak bearer
token with the admin role. Do not commit or log the token.

```bash
cp docs/development/.env.example .env
docker compose up --build
python db/seed/load_seed.py
```

| Component | Address |
| --- | --- |
| Kong application entry point | `http://localhost:8080` |
| Kong admin API (local only) | `http://localhost:8006` |
| Direct Next.js development port | `http://localhost:3000` |
| Case/OpenAPI | `http://localhost:8001/docs` |
| AI/OpenAPI | `http://localhost:8002/docs` |
| Knowledge/OpenAPI | `http://localhost:8003/docs` |
| Auth/OpenAPI | `http://localhost:8005/docs` |

Use `docker compose down` to stop without deleting data. Never add `-v` unless the user explicitly wants database data deleted.

## Run components independently

Docker is the canonical runtime. Use Compose to start one service and its declared dependencies:

```bash
docker compose up --build case
docker compose up --build auth
docker compose up --build ai
docker compose up --build knowledge
docker compose up --build web
```

The service images copy their test suites, so container-level tests must work:

```bash
docker compose run --rm auth python -m pytest -q
docker compose run --rm case python -m pytest -q
docker compose run --rm ai python -m pytest -q
docker compose run --rm knowledge python -m pytest -q
```

After the full stack and seed loader are running, execute `python scripts/smoke_test.py`. It must enter through Kong, render the Next.js home page, create/get/approve a case through Kong's service route, and search knowledge.

Host-based commands are for development convenience only.

Web:

```bash
cd web
npm ci
npm run dev
```

Each Python service follows the same workflow. Use ports 8001/8002/8003/8005 for case/ai/knowledge/auth:

```bash
cd services/case
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8001
```

## Test and validation rules

Run a service suite from its own directory so `app` resolves correctly:

```bash
cd services/case
python -m pytest -q
```

Minimum validation before opening a PR:

```bash
cd web && npm ci && npm test && npm run build && cd ..
for service in services/*; do (cd "$service" && python -m pytest -q); done
docker compose config --quiet
python -m compileall -q shared services db/seed
python scripts/smoke_test.py
```

On an environment that already has a `postgres-data` volume, `db/init/*.sql` and
`db/keycloak/retedai-realm.json` do not reach it: PostgreSQL runs its init scripts only
on an empty data directory, and Keycloak skips importing a realm that exists. See
[upgrading an environment you already have](docs/development/docker-development.md#upgrading-an-environment-you-already-have).

New endpoints require success, validation, authorization, and not-found tests where applicable. Mock external providers and network calls. Tests must not require live Anthropic, OpenAI, or PostgreSQL instances unless explicitly marked as integration tests.

For Next.js, keep Server Components as the default, use `"use client"` only for browser interaction, await dynamic `params`, and keep backend credentials in server-only variables. Browser code must use relative `/api/...` paths: Kong handles them in Compose, while `app/api/` provides the direct-port development fallback.

For the Compose application, browser `/api/*` calls are matched by Kong before the catch-all web route. Keep `gateway/kong.yml` and the Next.js fallback handlers behaviorally compatible. Kong passes the caller's `Authorization` header through unchanged, and each service verifies the Keycloak token itself; never trust identity headers such as `x-user-id`.

## Bitbucket and branch policy

This repository is hosted on Bitbucket and uses Bitbucket Pipelines in `bitbucket-pipelines.yml`; do not add GitHub Actions configuration.

Work flows through three levels: a task branch merges into the area branch that owns the change, the area branch merges into `dev` when the story is complete, and `dev` is promoted to `main` as a release.

- `main` and `dev` are protected; never push directly to either branch.
- `dev` contains only runnable commits that pass Bitbucket Pipelines.
- The area branches are `case`, `ai`, `knowledge`, `auth`, `database`, and `ui`. Each one owns the component of the same name.
- Create a task branch from the area branch that owns the work, named `SCRUM-<id>-<topic>` after its Jira issue. User Story 1 branches from `case`.
- Create it from a local branch, or pass `--no-track`. Running `git checkout -b <task> origin/<area>` makes the task branch track the area branch, and a later bare `git push` then writes straight to the area branch, bypassing review.
- Before opening or updating a PR, run `git fetch origin` then rebase onto the area branch you are targeting, resolve conflicts, and rerun validation.
- Target the area branch from task branches. Merge the area branch into `dev` through one reviewed PR once the story is done, and `dev` into `main` through a reviewed release PR after the dev environment is verified.
- Use rebase-and-merge or squash-and-merge. If a rebased branch must be updated remotely, use `--force-with-lease`, never `--force`.
- AI assistants must not commit, push, merge, or open PRs without explicit user authorization and must not alter Git identity.

Use Conventional Commits:

```text
feat(case): add persisted case repository
fix(web): forward approval errors
test(knowledge): cover keyword fallback
docs(repo): update local run guide
ci(bitbucket): validate service suites
```

## Definition of done

A change is ready when it follows component ownership, includes relevant tests, passes the required validation, updates contracts and environment examples, contains no secrets or generated artifacts, is rebased on the current area branch it targets, and reaches that area branch through a reviewed PR.
