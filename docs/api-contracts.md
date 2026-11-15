# API contracts

The public API is exposed by Kong at `http://localhost:8080`. Internal service ports remain published for development and OpenAPI inspection.

| Public prefix | Upstream |
| --- | --- |
| `/api/auth` | Auth service `/auth` |
| `/api/cases` | Case service `/cases` |
| `/api/ai` | AI service `/` |
| `/api/knowledge` | Knowledge service `/` |

## Auth service — `:8005`

- `GET /health` — service status.
- `POST /auth/dev-token` — issues a one-hour opaque development token when `AUTH_MODE=development`.
- `GET /auth/me` — resolves the bearer token to its development user.
- `DELETE /auth/session` — revokes the bearer token.

Development tokens are intentionally local and in memory. Production authentication must validate Keycloak-issued tokens instead of enabling this endpoint.

## Case service — `:8001`

- `GET /health` — service status.
- `GET /cases` — list cases.
- `POST /cases` — `{ "title": string, "description": string, "priority": string }`; returns `201` case.
- `GET /cases/{id}` — case detail or `404`.
- `PATCH /cases/{id}` — partial update of `title`, `description`, `priority`, or `status`; returns `200` with the complete case, including `updated_at`. At least one field is required; null and unknown fields are rejected. See [case update workflow](case-update-workflow.md) for validation, examples, and proposed status/authorization rules that are not yet enforced.
- `POST /cases/{id}/assign` — `{ "assignee_id": string }`; persists the assignee, assignment time, and audit action; returns `case_id`, `assigned_to`, `assigned_at`, and `assigned_by`.
- `POST /cases/{id}/assign` — `{ "assignee_id": string }`; assigns an engineer from the roster, replacing any current assignment. Returns `200` with `{ "case_id", "assigned_to", "assigned_at", "assigned_by" }`. Returns `404` if the case does not exist and `422` if the assignee is missing or not an available engineer.
- `POST /cases/{id}/approve` — `{ "note": string }`; requires `x-user-role: approver|admin` and returns the approved case.

Case detail and list responses include `assigned_to` (the stored engineer ID) and `assigned_at` (the latest assignment timestamp); both are `null` for a case that has never been assigned. The existing `assigned_engineer` field supplies display details when the ID matches the demo roster. If it does not match, `assigned_engineer` is `null`, but the stored ID and timestamp are still returned.

## AI service — `:8002`

- `GET /health` — service status.
- `POST /diagnose` — `{ "case_id": string, "question": string }`; returns `{ case_id, diagnosis, sources }`.
- `POST /cases/{case_id}/analyze` — no body; reads the case from the case service, gets the case's relevant knowledge from the knowledge service's `GET /cases/{case_id}/search` (ranked by meaning, without the case's own past-case record; an unreachable or failing knowledge service means no knowledge context rather than an error), and asks OpenAI (or the local fallback when `OPENAI_API_KEY` is unset) for a structured analysis. Saves each successful run, including local-fallback runs (`source_model: "local"`), to `ai_svc.analyses` before returning `200` with `{ case_id, causes: string[], recommendations: [{ step, text }], sources: string[], source_model, generated_at }`; `generated_at` is set by the database. A failed run saves nothing. Errors: `404` for a malformed or unknown case id, `502` when the provider fails or returns invalid output, `503` when the case service is unavailable or with `"Analysis could not be saved"` when the database rejects or cannot take the row, and `504` from Kong if the request exceeds its 60-second timeout. With Keycloak token checks (SCRUM-53): `401` for a missing, invalid or expired token, `403` without a ReTedAI role, and `503` with `"Authentication is unavailable"` when Keycloak's signing keys cannot be fetched.
  - **Proposed, awaiting implementation:** return `201` with the saved row's `id` and `requested_by`. The run must finish within 50 seconds (OpenAI timeout 20 seconds with 1 retry). The output is limited to 1–5 causes and 1–10 steps numbered in order, each at most 300 characters.
- `GET /cases/{case_id}/analysis` — returns the newest saved analysis for that case only, in the same shape as `POST /cases/{case_id}/analyze`, without calling the model. The case is first read from the case service as the caller. Errors: `404` with `"Case not found"` for a malformed or unknown case id, `404` with `"No analysis yet"` when the case has no saved analysis, `503` when the case service or the analysis store is unavailable, plus the same `401`/`403` token errors.

See [AI case analysis workflow](../services/ai/docs/case-analysis-workflow.md) for the communication flow, the case information sent to OpenAI, prompt-injection defences, the response format, and the full list of proposed changes.

## Knowledge service — `:8003`

- `GET /health` — service status.
- `POST /documents` — `{ "title": string, "content": string, "source_type"?: "runbook" | "past_case" | "doc", "source_ref"?: string }`; `source_type` defaults to `doc`, and `source_ref` holds the case id for a past case. Requires the `admin` role. Splits `content` into chunks of at most 2,000 characters, cutting at the coarsest boundary that fits — paragraph, then line, then sentence, then word — and keeping each heading with the paragraph after it. Embeds each chunk, prefixed with the title, with OpenAI `text-embedding-3-small` (1,536 dimensions), recording the model and a SHA-256 of the redacted text sent; a chunk whose text was already embedded with the same model reuses the stored vector without calling OpenAI. Stores the document and all its chunks in one transaction, so a document is never stored half-indexed. Returns `201` with `{ id, source_type, source_ref, title, content, chunks }`, where `chunks` holds every chunk in order. Errors: `422` for invalid fields, including `content` that is only whitespace, `503` with `"Embedding provider is unavailable"` when `OPENAI_API_KEY` is unset or the embedding call fails (nothing is stored), `503` with `"Knowledge store is unavailable"` when the knowledge store is unavailable.
- `GET /search?q=...` — `q` is 1–500 characters; a document matches when its title or content contains any query word (English stemming, stop words ignored), or when its closest chunk is similar in meaning to `q` (vector score at least `0.65`, comparing only vectors made by the current embedding model), so a document can match without sharing a word with the query. Each document appears once, however many of its chunks match. Returns up to 10 results `{ id, type, title, snippet, content, chunk, source_ref, score }`, only for documents whose `allowed_roles` include one of the caller's roles. No match, or a query of only stop words or punctuation, returns `200` with `[]`. When the embedding provider is unavailable, or does not answer within 2 seconds (no retry), it matches by words alone instead of failing, so the AI service's knowledge lookup keeps working. Errors: `422` for a missing, empty or over-long `q`, `503` when the knowledge store is unavailable, plus the `401`/`403` token errors.
  - `score` combines the keyword rank of the document (`0.9 × ts_rank_cd`, title words weighted over content words) with its closest chunk's vector score (`0.1 × (1 − cosine distance / 2)`), rounded to 4 decimals, so a word match still outranks a match by meaning alone. Results are sorted by `score` descending; ties go to runbooks, then past cases, then docs, then the most recently updated, then `id`, so the same query always returns the same order. The ranking runs in PostgreSQL, so ordering can only be verified by an `integration` test.
  - `chunk` is the full text of that best-matching chunk (at most 2,000 characters): the closest chunk by meaning, or, when matching by words alone, the chunk with the highest keyword rank. A document with no chunks from the current embedding model returns its whole `content`. The AI service sends `chunk`, not `content`, to its model, so a long document adds only the part that matched.
  - `snippet` is a `ts_headline` extract of the best-matching chunk of at most 240 visible characters, cut at a word boundary and ending in `…` when shortened. It is HTML-escaped; the only markup it contains is `<mark>…</mark>` around matched words, so it is safe to render as HTML. When only the title matches, or the document matched by meaning alone, the snippet is the start of the chunk with no highlights.
  - `content` is the full document text, used by the AI service as context.
- `GET /documents/{document_id}` — returns the selected document's full `{ id, type, title, content, source_ref }` details, provided the caller has at least one role in the document's `allowed_roles`. A missing, malformed, or inaccessible ID returns `404` with `"Knowledge result not found"`; store failures return `503`, plus the `401`/`403` token errors.
- `GET /cases/{case_id}/search` — No query string; returns knowledge documents relevant to one case, for display on Case Details (SCRUM-77). Reads the case from the case service as the caller, builds the query from its `title` and `description`, and searches by meaning as well as by words, so a document can match without sharing a word with the case. No generative AI model is called. Any ReTedAI role may call it; it returns `200` with `{ case_id, search_mode, results }`.
  - `results` holds 0–5 documents in the `/search` result shape plus `source_ref`: `{ id, type, title, snippet, content, chunk, source_ref, score }`. Each document appears once, however many of its chunks match, and only documents whose `allowed_roles` include one of the caller's roles are considered. A document is a candidate only when its closest chunk passes the `/search` meaning threshold (vector score at least `0.65`): a case's title and description share a few common words with almost any document, so shared words alone never qualify one. Weak matches are dropped rather than returned to fill five places, so an unrelated case returns `200` with `"results": []`. The case's own past-case document (`source_ref` equal to `case_id`) is never returned.
  - `search_mode` describes the whole response: `"hybrid"` when matching by meaning and by words, `"keyword_fallback"` when only word matching ran — because the embedding provider is unavailable. In fallback, a document qualifies on words alone when its keyword rank is at least `0.3`, which a single mention of one shared word in the document body (rank `0.286`) does not reach, so a fallback can return fewer results than `/search` would for the same text.
  - `score` is `0.3 × ts_rank_cd + 0.7 ×` the closest chunk's vector score, rounded to 4 decimals, so meaning decides the order and shared words break near-ties; in fallback it is `0.3 × ts_rank_cd`. It orders the results and nothing more: it is not a confidence or a probability, and scores from the two modes are not comparable. Ties are broken as in `/search`.
  - `snippet` follows the `/search` rules (at most 240 visible characters, HTML-escaped, only `<mark>` markup). It is taken from the document's best-matching chunk; a document matched only by meaning has no highlights.
  - `source_ref` is the original source when one exists — the case id for a past case — and `null` otherwise.
  - Access is checked by the token alone: the case service lets any authenticated ReTedAI user read any case, so there is no per-case permission to enforce here. Every request re-reads the case and applies the caller's current roles before either cache below is consulted, so nothing cached can bypass either.
  - **Ranked results (SCRUM-83):** a `hybrid` response is stored in Valkey, shared by every knowledge replica, for `KNOWLEDGE_CACHE_TTL_SECONDS` (default 300), so a repeat request skips the embedding call and the search query. An entry is keyed by the case id, its `title` and `description`, the caller's roles (order ignored), and a knowledge index version read from PostgreSQL on every request. The version covers every document's id, type, `allowed_roles` and `updated_at`, and every chunk's document and content hash, so a case edit, a change to the caller's roles, or any document added, removed, re-embedded or re-permissioned reaches fresh results on the next request. Callers with different roles never share an entry. `keyword_fallback` responses and errors are never stored. When `KNOWLEDGE_CACHE_URL` is unset or Valkey fails, the request is searched without the cache and still succeeds; after a Valkey failure the service logs one warning and skips the cache for 30 seconds. Known limit: editing a document's `content` directly in SQL without re-chunking it does not change the version, so cached results can show the old text until they expire; the service's own write paths always re-chunk.
  - **Query embedding:** unchanged case text (and any repeated `/search` text) reuses its vector from an in-memory cache of up to 1,000 entries per process, keyed by the embedding model and a SHA-256 of the redacted text, so it makes no OpenAI call. Failed embedding calls are not cached.
  - Errors: `404` with `"Case not found"` for a malformed or unknown case id (a malformed id is rejected before the case service is called), `401`/`403` when the case service rejects the forwarded token, `503` with `"Case service is unavailable"` or `"Knowledge store is unavailable"`, and `504` from Kong if the request exceeds its 60-second timeout, plus the same `401`/`403`/`503` token errors as `/search`. An embedding-provider failure is not an error: the response is `200` with `"search_mode": "keyword_fallback"`.

  ```json
  {
    "case_id": "4f9c2a1e-7b3d-4c8e-9a2f-1d6e5b8c3a70",
    "search_mode": "hybrid",
    "results": [
      {
        "id": "b2e7d4c1-3a5f-4e8b-9c6d-7f1a2b3c4d5e",
        "type": "runbook",
        "title": "Database Latency",
        "snippet": "1. Compare application <mark>latency</mark> with database query duration. 2. Inspect slow-query logs and recent query-plan changes. 3. Verify connection-pool saturation before increasing capacity…",
        "content": "# Database latency runbook\n\n1. Compare application latency with database query duration.\n2. Inspect slow-query logs and recent query-plan changes.\n3. Verify connection-pool saturation before increasing capacity.\n4. Prefer reversible index or query changes and record the evidence.\n",
        "chunk": "# Database latency runbook\n\n1. Compare application latency with database query duration.\n2. Inspect slow-query logs and recent query-plan changes.\n3. Verify connection-pool saturation before increasing capacity.\n4. Prefer reversible index or query changes and record the evidence.",
        "source_ref": null,
        "score": 0.8123
      }
    ]
  }
  ```

- **Text sent to OpenAI:** the case `title` and `description` for a case search, the `q` text for `/search`, and each document's title and chunk text when it is indexed — including documents with restricted `allowed_roles`. Nothing else leaves the service: no user ids, tokens, roles, document ids or results. Before sending, recognisable secrets and personal data are replaced with placeholders — private keys, JWTs, `Bearer`/`Basic` credentials, API keys (OpenAI, Anthropic, AWS, GitHub, Slack, Stripe, Google), credentials in connection strings, `password=`-style values, email addresses, card numbers, US social security numbers and phone numbers. IP addresses, hostnames and error codes are kept. Only the copy sent out is redacted, so keyword search still matches the stored text exactly. Redaction recognises formats, not meaning: names or addresses written in prose are still sent, so cases must still contain no credentials or customer personal data (see [AI case analysis workflow](../services/ai/docs/case-analysis-workflow.md)).


FastAPI publishes interactive OpenAPI documentation at `/docs` on each service port.
