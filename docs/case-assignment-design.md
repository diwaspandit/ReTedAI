# Case Assignment Design

## Concise Summary

Use the existing case assignment route and request/response schemas as the starting contract. Persist the current engineer's stable identity-provider user ID and the time of the latest assignment on the case; return those values from case reads. Keep the assignee nullable. Do not add a users table or a cross-service foreign key: this repository has no durable user directory to reference. Assignment can be implemented once the team identifies an authoritative engineer directory, a stable ID, and the rule for engineer availability.

## Current State

- `case_svc.cases` currently has no assignment columns. The assignment route already issues SQL against `assigned_to` and `assigned_at`, so the route and checked-in schema are not currently aligned. See [03_case_tables.sql](../db/init/03_case_tables.sql) and [main.py](../services/case/app/main.py).
- `AssignCaseRequest` already accepts `assignee_id`; `AssignCaseResponse` already returns `case_id`, `assigned_to`, `assigned_at`, and `assigned_by`. The route is `POST /cases/{case_id}/assign`, updates `updated_at`, and writes a case action. Reuse these names and schemas rather than defining duplicates. See [schemas.py](../services/case/app/schemas.py) and [main.py](../services/case/app/main.py).
- The `Case` model and repository serializer currently omit `assigned_to` and `assigned_at`; the case list/detail SQL does not select them. Consequently, a subsequent `GET /cases/{id}` cannot currently return assignment state. See [models.py](../services/case/app/models.py) and [db.py](../services/case/app/db.py).
- The auth service exposes `GET /auth/me`, but no user/engineer directory. Its development `User` has `id`, `email`, `name`, and role `analyst | approver | admin`; development IDs are newly generated when a token is issued. There is no engineer role or durable user store. See [models.py](../services/auth/app/models.py), [provider.py](../services/auth/app/provider.py), and [main.py](../services/auth/app/main.py).
- The case detail page is a Next.js Server Component that fetches one case and currently renders its heading, priority, diagnosis, and action timeline. It does not render an assignee or provide assignment controls. See [page.tsx](../web/app/cases/[id]/page.tsx).
- The API contract already documents the assignment route, but its underlying SQL assumptions are ahead of the checked-in schema/model. Kong routes public `/api/cases/*` requests to the case service. See [api-contracts.md](api-contracts.md) and [kong.yml](../gateway/kong.yml).

## Assignment Workflow

1. A support team member opens a case details page. The page fetches the case, including nullable current assignment fields. A new case starts with `assigned_to = null` and `assigned_at = null`; the page displays **Unassigned** and an **Assign engineer** action.
2. The page loads selectable engineers from the authoritative engineer directory (source and endpoint are an open dependency below). The selection control displays human-readable names and submits the selected engineer's stable ID, never a display name.
3. The user selects an engineer and confirms. The UI sends `POST /api/cases/{id}/assign` with `{ "assignee_id": "<stable-user-id>" }`. The public request is proxied through Kong to `POST /cases/{case_id}/assign` in the case service.
4. The case service validates the case ID, confirms that the case exists, validates that the selected identity is a known, eligible engineer, then atomically replaces the current assignment, stamps `assigned_at` and `updated_at`, and records the acting user in the case action log. The existing authentication dependency supplies the actor ID; production identity/authorization must come from verified claims, not Kong's current development headers.
5. On success, the API returns the current assignment. The UI updates or refetches the case, shows the engineer's name and assignment confirmation, and changes the action to **Change engineer** (or **Reassign engineer**). A later assignment uses the same endpoint and replaces the current assignee.
6. On failure, the case and displayed assignment remain unchanged. The UI keeps the current selection/form context, shows an actionable error, and allows retry. If the client cannot tell whether a request committed (for example, a network interruption), it refetches the case before inviting a retry.

### Reassignment and initially unassigned cases

An unassigned case follows the same selection and confirmation flow; null assignment is a normal initial state, not an error. Reassignment is an overwrite of the current assignment, not a second active assignee. The response and subsequent case retrieval report the new ID and latest assignment time. If the existing action timeline is retained as the minimal audit trail, record each change with actor, timestamp, prior ID (if any), and new ID; do not require a separate history table unless product requirements call for a richer assignment history.

## Engineer Selection

The only user-related system in the repository is the auth service. Its current `GET /auth/me` endpoint resolves the signed-in user; it does not list users or engineers. The auth model's `analyst` role must not be treated as “support engineer” without an explicit product decision. The development token issuer accepts a caller-provided name/email and creates a fresh UUID per token, so these IDs are not a reliable persistent directory or roster.

The engineer picker therefore needs a read-only roster from the authoritative identity provider/directory through an agreed service boundary. Prefer consuming an existing enterprise directory/Keycloak-backed roster if one is available; the repository does not show one today. The owner and public route for exposing eligible identities must be agreed before the picker can be fully wired. Do not seed a new `users` table or make up engineer records as part of this story.

Use the identity provider's immutable, stable user identifier (such as its established subject/ID) as the submitted `assignee_id` and persisted assignee value. Keep display name/email as directory presentation data, not the key. The current development UUID can exercise the shape locally but is not a durable production identity contract.

“Available” is not defined in the repository. Do not infer availability from the existing auth roles, session validity, or a fabricated capacity/status field. Product/operations must define whether it means an active support engineer, a currently on-duty engineer, an engineer below a workload limit, or another policy. Until then, selection eligibility means only whatever the authoritative directory can explicitly guarantee, and the unresolved availability rule remains visible.

## Case Data Model

Task 3 should extend `case_svc.cases` with the current assignment fields:

| Field | Proposed type | Nullability | Meaning |
| --- | --- | --- | --- |
| `assigned_to` | `VARCHAR(255)` | nullable | Stable engineer/user ID from the authoritative identity provider; `NULL` means unassigned. This matches the existing SQL and response terminology. |
| `assigned_at` | `TIMESTAMPTZ` | nullable | Time of the most recent successful assignment or reassignment; `NULL` while unassigned. |

Add `assigned_to` and `assigned_at` to the `Case` response model and to the repository's list/detail row selection and mapping. This lets both case-list and case-detail reads reflect the current assignment. Keep `updated_at` as the existing general case modification timestamp and advance it on every successful assignment.

No foreign key to an auth user table is appropriate in the current design: no such table exists, and auth owns identity while the case service owns case state. A cross-service FK would couple persistence ownership and block use of an external identity provider. Store the stable external ID as a nullable scalar. Revisit a foreign key only if the architecture later establishes a durable, locally owned identity table in the same database and explicitly chooses that coupling.

The current `case_actions` table already records an actor and timestamp, and the assignment route already appends an action. That is sufficient for a lightweight audit/timeline record if it records old/new IDs on reassignment. The acceptance criteria require the current assignment, not a separately queryable assignment history; whether a dedicated history is needed remains an open product question.

## API Contract

Reuse the existing schemas in `services/case/app/schemas.py` and existing route path. No duplicate assignment DTOs are proposed.

| Operation | Contract |
| --- | --- |
| Assign or reassign | `POST /cases/{case_id}/assign` (public via `/api/cases/{case_id}/assign`); JSON body `{ "assignee_id": "<stable-user-id>" }`. The same operation handles initial assignment and reassignment. |
| Success | `200 OK`; existing `AssignCaseResponse`: `{ "case_id": string, "assigned_to": string, "assigned_at": datetime, "assigned_by": string }`. `assigned_to` is the stable ID, and `assigned_by` is the authenticated actor ID. |
| Read current state | Existing `GET /cases/{case_id}` returns the `Case`, extended with `assigned_to: string | null` and `assigned_at: datetime | null`. It must reflect the most recent successful assignment. |
| Engineer options | No roster endpoint exists today. Define a directory read contract before UI integration; it should return stable IDs and display names, and only identities eligible under the agreed availability rule. Do not treat `GET /auth/me` as a roster. |

Expected errors: `404` when the case does not exist; `422` for a missing/malformed assignee ID or a selected identity that is unknown/ineligible (consistent with the route's existing validation response); `401` for missing/invalid authentication and `403` for an authenticated actor not authorized to assign, once verified identity/role enforcement is defined. A directory outage should fail closed rather than accept an unvalidated ID; return a service error (for example `503`) and leave the case unchanged. The current route advertises `404` and `422`; its authorization and directory validation behavior are not yet implemented as a complete contract.

Update `docs/api-contracts.md` to clarify the nullable detail fields, assignment/reassignment semantics, and error behavior when the endpoint work is implemented. Keep the Next.js fallback behavior aligned with the Kong route if a fallback handler is added; browser calls must remain relative `/api/...` paths.

## Case Details UI

- **Unassigned:** show “Unassigned” in the case information and an **Assign engineer** action.
- **Assigned:** show the selected engineer's display name (optionally email as secondary identification), not only the raw ID; retain the ID in API/state. Show the latest assignment time if useful in the case information.
- **Action:** show **Change engineer** or **Reassign engineer** when an assignee exists. Both actions open the same selection flow.
- **Selection:** use a labeled, keyboard-accessible select/search control populated from the agreed engineer directory. Identify options by stable ID and render the directory's name. Do not allow submission without a selection; clearly show an empty/unavailable roster state.
- **Confirmation:** require an explicit submit/confirm action; disable duplicate submission while pending. On success, render the returned current assignment and a status confirmation.
- **Error:** render API validation/authorization/service failures as an accessible alert, preserve the prior case assignment, and allow correction or retry. A failed reassignment must not make the case appear unassigned.

Because the current detail page is a Server Component, keep case retrieval server-side and place only the interactive assignment control in a small client component, consistent with the existing Next.js App Router guidance.

## Acceptance-Criteria Mapping

| Acceptance criterion | Design response |
| --- | --- |
| Select an available support engineer | Directory-backed picker by stable ID; requires a defined eligibility/availability rule and roster source. |
| Store selected engineer as case assignee | Nullable `case_svc.cases.assigned_to` stores the stable ID; `assigned_at` records the latest successful change. |
| Display engineer on case details | Case GET returns current assignment; UI resolves the ID to a directory display name and shows it. |
| Reassign to another engineer | The same assignment operation replaces `assigned_to`, refreshes `assigned_at`, and records the change. |
| Record current assignment in case information | Case model/API exposes `assigned_to` and `assigned_at`; case reads return current values. |

## Dependencies, Blockers, and Open Questions

### Implementation blockers

- **Engineer roster and durable identity:** there is no engineer-list endpoint or persistent directory in the repository. The current development auth IDs are regenerated per token. The team must identify the source of truth and stable user ID before validating and persisting real assignees or reliably displaying their names.
- **Availability and eligibility:** no definition or data field for “available” exists. The team needs an eligibility rule and a source that can answer it before the acceptance criterion can be completed end to end.
- **Schema/model mismatch:** the checked-in case table lacks `assigned_to` and `assigned_at`, though the current route references both; the `Case` model and repository reads omit both as well. Task 3 must bring these layers into alignment before the current assignment route can work against the checked-in schema and appear in detail reads.

### Questions that can be resolved during implementation

- Should assignment be limited to a specific support-team role, and which identity-provider claim maps to it? Existing `analyst`, `approver`, and `admin` roles do not answer that question. The current Kong route injects development headers, so those headers are not a production authorization basis.
- Is the existing `case_actions` timeline record (including prior and new assignee IDs) sufficient, or is a dedicated, queryable assignment history required? The stated criteria require current assignment only.
- Should a valid-but-unknown or unavailable engineer return `422` or `404`? This design recommends `422` because the case exists but the submitted assignment is not processable; confirm API-wide error conventions before finalizing.
- Should the details view show assignment time and/or the assigning actor? The current response schema supports both assignment time and actor, while the acceptance criteria require only the current engineer.
