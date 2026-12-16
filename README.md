# ReTedAI

> An AI-assisted IT support platform. Engineers manage support cases, get AI analysis grounded in the team's runbooks and past resolutions, and approve every action before it happens.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20%2B%20pgvector-4169E1?logo=postgresql&logoColor=white)
![Keycloak](https://img.shields.io/badge/Keycloak-26-4D4D4D?logo=keycloak&logoColor=white)
![Kong](https://img.shields.io/badge/Kong-gateway-003459?logo=kong&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![AWS](https://img.shields.io/badge/AWS-ECS%20Fargate-FF9900?logo=amazonwebservices&logoColor=white)

![ReTedAI](./image/ReTedAI.jpg)

## Table of contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
  - [System overview](#system-overview)
  - [Services](#services)
  - [AI case analysis flow](#ai-case-analysis-flow)
  - [Design decisions](#design-decisions)
  - [AWS deployment](#aws-deployment)
- [Tech stack](#tech-stack)
- [Repository structure](#repository-structure)
- [Getting started](#getting-started)
- [Testing](#testing)
- [API overview](#api-overview)
- [Documentation](#documentation)
- [Roadmap](#roadmap)
- [Team](#team)

## Overview

IT support engineers spend much of their time re-investigating problems someone on the team has already solved. ReTedAI pairs a case management system with a knowledge base built from runbooks and previously resolved cases. When an engineer asks for analysis, the AI service retrieves the most relevant knowledge and asks a language model for likely causes and troubleshooting steps. The engineer reviews the recommendation and decides what to do.

**Built for:** IT support engineers, help desk technicians, system administrators, and enterprise IT teams.

## Features

| Area | What it does |
| --- | --- |
| **Case management** | Create, list, edit, and assign support cases with status, priority, assignee, and an audit trail of actions. Assignees come from a directory backed by Keycloak. |
| **AI case analysis** | Analyze a case into likely causes, numbered troubleshooting steps, and cited sources. Every run is saved against the case, so earlier analyses can be reviewed without calling the model again. |
| **Knowledge search** | Hybrid search over runbooks, documents, and past cases. Keyword ranking in PostgreSQL is combined with vector similarity from pgvector embeddings, and results are filtered by the caller's roles. |
| **Related knowledge on each case** | Each case page shows up to five relevant documents, ranked by meaning. |
| **Confirmed resolutions** | Resolving a case requires the engineer's confirmed fix. The resolution is published to the knowledge base automatically, and withdrawn if the case is reopened. |
| **Authentication and roles** | Keycloak single sign-on with `analyst`, `approver`, and `admin` roles. Every backend service verifies the caller's token itself. |
| **Human approval** | Actions are approved explicitly by a user with the `approver` or `admin` role. |
| **Graceful degradation** | Search falls back to keyword matching when the embedding provider is down, works without the cache when Valkey is down, and AI analysis uses a local response when no model key is set. |

## Architecture

ReTedAI is a set of small services, each owning its own data. They communicate only over HTTP. A single Kong gateway is the public entry point, and Keycloak is the identity provider for users and services.

### System overview

```mermaid
flowchart LR
    user(["Support engineer<br/>(browser)"])

    subgraph edge["Entry point"]
        kong["Kong API gateway<br/>DB-less, :8080"]
    end

    subgraph app["Application services"]
        web["Web UI<br/>Next.js 16"]
        auth["Auth service<br/>FastAPI"]
        case["Case service<br/>FastAPI"]
        ai["AI service<br/>FastAPI"]
        knowledge["Knowledge service<br/>FastAPI"]
    end

    subgraph data["Data and identity"]
        pg[("PostgreSQL 16 + pgvector<br/>one schema per service")]
        valkey[("Valkey<br/>search cache")]
        keycloak["Keycloak<br/>OIDC identity"]
    end

    subgraph ext["External providers"]
        llm["OpenAI / Anthropic<br/>LLM"]
        emb["OpenAI<br/>embeddings"]
    end

    user -->|HTTPS| kong
    user -.->|sign in| keycloak
    kong -->|"/"| web
    kong -->|"/api/auth"| auth
    kong -->|"/api/cases"| case
    kong -->|"/api/ai"| ai
    kong -->|"/api/knowledge"| knowledge

    ai -->|read case| case
    ai -->|retrieve context| knowledge
    ai --> llm
    case -->|publish resolved cases| knowledge
    knowledge -->|read case| case
    knowledge --> emb
    knowledge --> valkey

    case --> pg
    ai --> pg
    knowledge --> pg
    keycloak --> pg
```

Every service validates the caller's Keycloak access token against Keycloak's signing keys (JWKS). Kong passes the `Authorization` header through unchanged and does no authentication of its own.

### Services

| Service | Responsibility | Port | Data |
| --- | --- | --- | --- |
| **Kong** ([`gateway/`](gateway/)) | Single public entry point. Routes pages to the web app and `/api/*` to the owning service. | 8080 | Declarative config, no database |
| **Web** ([`web/`](web/)) | Next.js App Router UI: case list, case details, new case, knowledge search, sign-in. | 3000 | None |
| **Auth** ([`services/auth/`](services/auth/)) | Returns the signed-in user's identity and roles from a verified token (`GET /auth/me`). | 8005 | `auth_svc` |
| **Case** ([`services/case/`](services/case/)) | Case lifecycle, assignment, approval, audit actions, and syncing confirmed resolutions to knowledge. | 8001 | `case_svc` |
| **AI** ([`services/ai/`](services/ai/)) | Retrieval-augmented case analysis: gathers context, builds a constrained prompt, calls the model, saves the result. | 8002 | `ai_svc` |
| **Knowledge** ([`services/knowledge/`](services/knowledge/)) | Document ingestion, chunking, embeddings, hybrid search, and a role-aware result cache. | 8003 | `knowledge_svc` (pgvector) |
| **Keycloak** | Users, roles, and OIDC tokens for the browser and for service-to-service calls. | 8180 | `keycloak` database |

Token verification lives in one module, [`shared/auth.py`](shared/auth.py), which every Python service includes in its image.

### AI case analysis flow

```mermaid
sequenceDiagram
    actor Engineer
    participant Kong as Kong gateway
    participant AI as AI service
    participant Case as Case service
    participant K as Knowledge service
    participant LLM as Model provider
    participant DB as PostgreSQL (ai_svc)

    Engineer->>Kong: POST /api/ai/cases/{id}/analyze (Bearer token)
    Kong->>AI: POST /cases/{id}/analyze
    AI->>AI: Verify Keycloak token
    AI->>Case: GET /cases/{id} (as the caller)
    Case-->>AI: Case title and description
    AI->>K: GET /cases/{id}/search
    K-->>AI: Top knowledge chunks (hybrid ranked)
    AI->>LLM: Constrained prompt + retrieved context
    LLM-->>AI: Causes, steps, sources (structured)
    AI->>DB: Save analysis
    AI-->>Engineer: Analysis with sources
    Note over Engineer: Engineer reviews and decides,<br/>approval is a separate explicit step
```

When a case is resolved, the case service saves the resolution and queues a knowledge sync in the same transaction. After the commit it publishes the case to the knowledge service using its own service-account token. If the knowledge service is unreachable, the sync stays pending and is retried. It never reopens the case.

### Design decisions

- **One gateway, many owners.** Kong is the only public entry point. Each `/api/*` prefix maps to exactly one service, and each service owns its own schema. No service imports another service's code.
- **Zero-trust between services.** Identity headers such as `x-user-id` are never trusted. Each service verifies the token itself, and service-to-service calls use a Keycloak client-credentials token.
- **Hybrid retrieval.** General search ranks results as `0.9 × keyword rank + 0.1 × vector similarity`, so exact word matches lead. Case-related search uses `0.3 × keyword + 0.7 × vector`, so meaning leads. Embeddings use OpenAI `text-embedding-3-small` (1,536 dimensions).
- **Privacy before the provider.** Text sent for embedding has recognizable secrets and personal data (keys, tokens, emails, card numbers, and similar) replaced with placeholders. Only the outgoing copy is redacted.
- **Cache without staleness.** Ranked results are cached in Valkey per case, per role set, and per knowledge-index version, so a change to any document or permission is visible on the next request.
- **Fail soft.** The provider, the cache, and knowledge sync are all optional at runtime. The core case workflow keeps working when any of them is unavailable.

### AWS deployment

The project was deployed to AWS (`us-east-2`) with CloudFormation templates in [`docs/deploy/`](docs/deploy/).

```mermaid
flowchart LR
    dns["Cloudflare DNS<br/>(DNS only)"] --> alb["Application Load Balancer<br/>HTTPS via ACM, HTTP→HTTPS 301"]
    alb --> kong["Kong<br/>ECS Fargate"]

    subgraph ecs["ECS Fargate cluster · Cloud Map: retedai.local"]
        kong
        web["Web"]
        auth["Auth"]
        case["Case"]
        ai["AI"]
        knowledge["Knowledge"]
        keycloak["Keycloak"]
    end

    kong --> web & auth & case & ai & knowledge & keycloak
    case & ai & knowledge & keycloak --> rds[("Amazon RDS<br/>PostgreSQL")]
    ecr[("Amazon ECR<br/>images")] -.-> ecs
    sm["Secrets Manager<br/>DB URLs, API keys"] -.-> ecs
```

- **Single public target.** The load balancer forwards only to Kong. All other services are reachable only inside the VPC through Cloud Map service discovery.
- **Per-service auto-scaling.** Each service scales independently on Fargate between a minimum of 1 task and its own maximum. The scaling demonstration is recorded in [`docs/deploy/evidence/scrum-89/`](docs/deploy/evidence/scrum-89/).
- **Secrets.** Database URLs, provider API keys, and Keycloak credentials come from AWS Secrets Manager, never from images or build arguments.
- **Cost control.** The environment is torn down between demos. The [cost and teardown runbook](docs/deploy/cost-and-teardown.md) covers daily cost, teardown, and rebuild.

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | Next.js 16 (App Router), React 19, TypeScript, keycloak-js |
| Backend | Python, FastAPI, Uvicorn, httpx, psycopg 3 |
| AI | OpenAI (analysis and embeddings), Anthropic (optional diagnosis provider), retrieval-augmented generation |
| Data | PostgreSQL 16, pgvector, Valkey |
| Identity | Keycloak 26 (OIDC, realm roles, client credentials) |
| Gateway | Kong (DB-less, declarative) |
| Infrastructure | Docker Compose; AWS ECS Fargate, ALB, ACM, RDS, ECR, Cloud Map, Secrets Manager, CloudFormation |
| Testing | pytest, Vitest, Testing Library, k6 load script, end-to-end smoke test through Kong |

## Repository structure

```text
retedai/
├── gateway/            Kong declarative routes and startup script
├── web/                Next.js frontend (app/, components/, tests/)
├── services/
│   ├── auth/           Identity endpoint
│   ├── case/           Cases, assignment, approval, resolution sync
│   ├── ai/             RAG orchestration, prompts, saved analyses
│   └── knowledge/      Ingestion, chunking, embeddings, hybrid search, cache
├── shared/             Keycloak token verifier included in every Python service image
├── db/
│   ├── init/           Database, schemas, and pgvector setup
│   ├── keycloak/       Development and production realm definitions
│   └── seed/           Demo runbooks and past cases
├── scripts/            Smoke test, image publishing, realm provisioning, load tests
├── docs/               Architecture, API contracts, testing, deployment, sprint reviews
└── docker-compose.yml  Full local stack
```

## Getting started

### Prerequisites

- Docker Desktop or Docker Engine with Compose v2, with at least 4 GB of memory available to Docker.
- Python 3 on the host, for the seed loader and smoke test.
- Free ports: `3000`, `5432`, `8001`–`8003`, `8005`, `8006`, `8080`, `8180`.
- Optional: an `OPENAI_API_KEY` for model-backed analysis and semantic search. Without it, analysis uses a local fallback and search uses keywords only.

### Run the full stack

```bash
git clone https://github.com/diwaspandit/ReTedAI.git
cd ReTedAI
cp docs/development/.env.example .env    # add your API keys here if you have them
docker compose up --build -d --wait
python db/seed/load_seed.py              # load demo runbooks and past cases
python scripts/smoke_test.py             # end-to-end check through Kong
```

Then open **http://localhost:8080** and sign in. The development realm includes the demo users `analyst`, `approver`, and `admin`, each with the password matching its username. They are for local development only.

| Component | Address |
| --- | --- |
| Application (through Kong) | http://localhost:8080 |
| Keycloak sign-in and admin console | http://localhost:8180 |
| Case API docs | http://localhost:8001/docs |
| AI API docs | http://localhost:8002/docs |
| Knowledge API docs | http://localhost:8003/docs |
| Auth API docs | http://localhost:8005/docs |

Stop the stack with `docker compose down`. Adding `-v` also deletes the database volume.

See the [Docker development guide](docs/development/docker-development.md) for running a single service, rebuilding, and troubleshooting.

## Testing

```bash
# Backend: each service's suite, inside its container
docker compose run --rm case python -m pytest -q
docker compose run --rm ai python -m pytest -q
docker compose run --rm knowledge python -m pytest -q
docker compose run --rm auth python -m pytest -q

# Frontend
cd web && npm ci && npm test && npm run build
```

Unit tests mock external providers and the network, so they need no API keys. PostgreSQL integration tests are opt-in through `TEST_DATABASE_URL`. See [docs/testing.md](docs/testing.md) for integration tests, the acceptance-criteria mapping, and deployment verification.

## API overview

All endpoints sit behind Kong at `/api/...` and require a Keycloak bearer token.

| Method and path | Purpose |
| --- | --- |
| `GET /api/auth/me` | Current user's identity and roles |
| `GET /api/cases` · `POST /api/cases` | List or create cases |
| `GET /api/cases/{id}` · `PATCH /api/cases/{id}` | Read or update a case, including resolving it with a confirmed resolution |
| `POST /api/cases/{id}/assign` | Assign an engineer |
| `POST /api/cases/{id}/approve` | Approve (requires `approver` or `admin`) |
| `POST /api/ai/cases/{id}/analyze` | Run AI analysis and save it |
| `GET /api/ai/cases/{id}/analysis` | Latest saved analysis |
| `GET /api/knowledge/search?q=` | Hybrid knowledge search |
| `GET /api/knowledge/cases/{id}/search` | Knowledge related to a case |
| `GET /api/knowledge/documents/{id}` | Full knowledge document |
| `POST /api/knowledge/documents` | Add a document (requires `admin`) |

Full request and response contracts, status codes, and error behavior are in [docs/api-contracts.md](docs/api-contracts.md).

## Documentation

| Document | Contents |
| --- | --- |
| [API contracts](docs/api-contracts.md) | Every endpoint, its validation rules, and its errors |
| [Docker development guide](docs/development/docker-development.md) | Local setup, single services, Keycloak administration |
| [Testing](docs/testing.md) | Test suites, integration tests, verification records |
| [AWS deployment](docs/deploy/ecs.md) | ECS services, Keycloak in production, auto-scaling, secrets |
| [Load balancer and HTTPS](docs/deploy/README.md) | ALB, ACM certificate, DNS, acceptance checks |
| [Cost and teardown](docs/deploy/cost-and-teardown.md) | Cost tracking, teardown, and rebuild |
| [AI case analysis workflow](services/ai/docs/case-analysis-workflow.md) | Prompt design, data sent to the model, prompt-injection defenses |
| [Sprint reviews and user stories](docs/sprint-reviews.md) | Original user stories, Sprint 1–3 reviews, contributions |

## Roadmap

- **Notifications** for case events such as assignment, reassignment, and status changes.
- **Platform health view** showing service and dependency availability in one place.

## Team

ReTedAI was built by Team Luna over three sprints, with work tracked in Jira:

- Smith Chakradhar
- Widyane Kasbi
- Ruben Luna Tienda
- Diwas Pandit
- Dipesh Pandit

Each member's sprint-by-sprint contributions are in [docs/sprint-reviews.md](docs/sprint-reviews.md).
