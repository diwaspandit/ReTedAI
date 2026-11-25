# Case Update Workflow and Validation Rules

## Scope and sources

This document addresses [SCRUM-17](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-17), **Re-evaluate the Case Update Workflow and Validation Rules**, under [SCRUM-7](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-7), **Update a support case**. Both Jira descriptions were reviewed on October 2, 2026. The implementation baseline is `case` at `4c2b46d`.

SCRUM-17 requires editable fields, required-field rules, valid priorities and statuses, an update request/response contract, and last-updated timestamp behavior. This is a design document; proposed rules below do not imply that the corresponding implementation or tests are complete.

## Existing implementation

- SCRUM-18 provides `PATCH /cases/{case_id}`, `UpdateCasePayload`, validation, a PostgreSQL update, and a `case.updated` action in [main.py](../services/case/app/main.py).
- SCRUM-19 adds `CaseRepository.update()` in [db.py](../services/case/app/db.py). The endpoint still executes its own SQL and does not call this method. The repository method does not write the endpoint's audit action and has different handling for nulls and empty changes.
- The [Case model](../services/case/app/models.py) returns `description`, `priority`, `status`, `created_at`, and `updated_at`. Use these names; `summary` and priority `urgent` are not the current update contract.
- The [case detail page](../web/app/cases/[id]/page.tsx) renders details, assignment, diagnosis, and timeline. It does not yet render an edit form or last-updated time. The [Next.js fallback route](../web/app/api/cases/[id]/route.ts) currently implements only GET.
- SCRUM-20 owns the edit interface and API connection. SCRUM-21 owns update-feature tests.

## Update workflow

1. Open a case and fetch its persisted details. Show title, description, priority, status, and last-updated time. Show an **Edit case** action to an authorized support engineer.
2. Open an edit form populated from the fetched values. Keep case retrieval in the Server Component and editing in a small client component. Preserve the existing assignment and diagnosis controls.
3. Let the engineer change title, description, priority, or status. Keep all four fields populated in the form. **Cancel** discards unsaved edits without sending a request or changing the timestamp.
4. Validate the form, then send only changed fields to `PATCH /api/cases/{id}`. If nothing changed, disable Save or report that there are no changes; do not send `{}`. Disable duplicate submissions while saving.
5. The server validates every supplied field and the actor's permissions. Save the case fields, `updated_at`, and audit action in one database transaction. Reject the entire update if any supplied field is invalid.
6. On `200 OK`, display the returned case, refresh the details/timeline, close the editor, and announce **Case updated** through an accessible status message. Reopening the case must fetch persisted values, not a browser-only draft.
7. On rejection, preserve the user's edits, show field errors or a clear form error, and allow correction. On a network timeout, the write may already have committed: refetch before retrying, preserve the draft, and let the user compare it with stored values.

## Editable fields and required values

All four fields are required on a stored case. A PATCH request does **not** have to repeat all four: omitted fields retain their existing values. At least one editable field must be supplied. Explicit nulls cannot clear required fields.

| Field | Rule | Implementation status |
| --- | --- | --- |
| `title` | String, trim surrounding whitespace, 3–160 characters after trimming. | Enforced by `UpdateCasePayload`. |
| `description` | String, trim surrounding whitespace, 10–5000 characters after trimming. Preserve internal whitespace and line breaks. | Enforced by `UpdateCasePayload`. |
| `priority` | Exactly `low`, `medium`, `high`, or `critical`, after trimming. Values are lowercase and case-sensitive. | Enforced by `UpdateCasePayload`. |
| `status` | Proposed set: `open`, `approved`, or `resolved`, with the transition restrictions below. | Currently only a trimmed string of 1–32 characters is enforced. The enum and transition policy need implementation. |

Reject unknown fields, including `summary`, `id`, `created_at`, `updated_at`, `created_by`, assignment fields, diagnosis, comments, and actions. Those are not editable through this endpoint. Reject empty bodies, null fields, incorrect types, whitespace-only required text, and out-of-range values with `422`. The server is authoritative; browser validation uses the same rules for earlier feedback.

### Status policy proposed for team review

The proposed values match the current [case-list filters](../web/components/CaseList.tsx). Jira asks for valid statuses but does not prescribe the values or transitions. The following policy makes that decision explicit without presenting it as an already enforced rule:

| Current status | Requested status | Proposed handling |
| --- | --- | --- |
| `open` | `resolved` | Allow an authorized case editor to resolve the case. |
| `resolved` | `open` | Allow an authorized case editor to reopen the case for investigation. |
| `approved` | `open` or `resolved` | Allow only `approver` or `admin`; reject other roles with `403`. Retain the prior approval action in history. |
| `open` or `resolved` | Same status | Accept as a valid value; prefer omitting unchanged fields in the UI. |
| Any, including `approved` | `approved` | Reject through PATCH with `409`; PATCH never accepts `approved`, even as a no-op. Use the separate approval action. |
| Any | An unsupported value | Reject with `422`. |

Transition errors deliberately use `409 Conflict`: the value is a supported status, but the requested change is not allowed through this route or from the case's current state. Unsupported or malformed values remain `422`, and permission failures use `403`, as in the `approved` row above.

Entering `approved` must use `POST /cases/{id}/approve`, which currently requires `approver` or `admin`. A general edit must not bypass that permission check. The existing PATCH route currently permits arbitrary status strings, including `approved`; closing that gap is follow-up implementation work. The approval endpoint also needs a review of which source statuses it should accept.

Title, description, and priority may be edited without changing status under this proposal. Leaving `approved` requires the same `approver` or `admin` role as entering it, so a general editor cannot undo an approval. Whether editing an approved case's other fields should invalidate its approval remains a product decision. If legacy rows contain another status, display the stored value without silently rewriting it; agree a migration or mapping before enforcing the enum across existing data.

## Request and response contract

Browser route: `PATCH /api/cases/{id}`. Internal route: `PATCH /cases/{case_id}`. Send JSON with `Content-Type: application/json`. Kong routes the public request to the case service; SCRUM-20 must add matching PATCH support to the Next.js direct-port fallback.

Example request containing only changed fields:

```json
{
  "description": "Checkout latency persists after restarting the worker.",
  "priority": "high"
}
```

Success is `200 OK` with the complete existing `Case` response, not just the changed fields. For example (illustrative IDs and timestamps):

```json
{
  "id": "d450ac8a-462a-4c48-9a45-865d5293edda",
  "title": "Checkout latency",
  "description": "Checkout latency persists after restarting the worker.",
  "priority": "high",
  "status": "open",
  "diagnosis": null,
  "assigned_engineer": null,
  "comments": [],
  "actions": [
    {
      "id": "c3e0c581-0f7c-4fb7-bbe0-07234ce39314",
      "action": "case.updated: description, priority",
      "actor": "engineer-id",
      "created_at": "2026-10-02T18:00:00Z"
    }
  ],
  "created_at": "2026-10-01T18:00:00Z",
  "updated_at": "2026-10-02T18:00:00Z"
}
```

Existing actions remain in the response; the example shows only one for brevity. `assigned_engineer` retains its current value and may be an object rather than null.

| Response | Meaning and UI handling |
| --- | --- |
| `200` | Update committed; display returned values and timestamp. |
| `404` | Missing case or malformed case UUID, for an otherwise valid request. Display “Case not found”; stop retrying that ID. |
| `409` | Valid status value, but the requested transition is not allowed. Show the string `detail` describing the restriction as a form error and keep the user's edits. |
| `422` | Invalid request. Render FastAPI `detail` entries as readable errors and associate `loc` field names with form inputs. |
| `401` / `403` | Intended verified-auth behavior: missing/invalid identity or insufficient editing permissions. Do not report a successful save. These checks are not complete in the current update route. |
| `5xx` or network failure | Report that saving could not be confirmed, preserve edits, and refetch before retrying an uncertain write. |

Do not treat development `x-user-id` / `x-user-role` headers as verified production identity. [deps.py](../services/case/app/deps.py) currently defaults to `local-user` and `analyst`; it does not authenticate a support engineer. The team must map the support-engineer role to verified identity claims and define case-edit permissions. This document does not invent that mapping.

## Persistence, timestamps, and audit

Reuse the existing `case_svc.cases.updated_at TIMESTAMPTZ` column in [03_case_tables.sql](../db/init/03_case_tables.sql). The database sets `updated_at = NOW()` within each successful PATCH transaction. Clients never supply it. Preserve `created_at`, the case ID, and all omitted fields.

Return the stored timestamp as an ISO 8601 value with a timezone offset. The UI should display **Last updated** in the viewer's local timezone. Reading, opening the editor, cancelling, validation failure, and a rolled-back transaction must not advance it. A valid PATCH that supplies an unchanged value currently still writes and refreshes the timestamp; retain that behavior unless the team explicitly chooses no-op detection. The UI avoids these requests where possible. Separate assignment and approval writes also update this general modification timestamp.

Keep the case update and the `case.updated` action atomic. The current endpoint records the supplied field names, actor, and action timestamp; it does not store before/after values. That is enough for this story's last-updated requirement, which does not demand a separate history table. Concurrent requests currently use last-write-wins for overlapping fields; there is no version or ETag check. Partial updates reduce accidental overwrites of unrelated fields but do not prevent concurrent edits to the same field.

Consolidate persistence in SCRUM-19's repository method only if the refactor preserves request validation, timestamp behavior, and the audit transaction. Calling its current implementation directly would lose the update action. Do not restore in-memory `_items` or `_lock` code when integrating SCRUM-20.

## Acceptance criteria and verification handoff

These are planned checks for SCRUM-21 and integration review, not claims of passing tests.

| SCRUM-7 acceptance criterion | Design response and verification |
| --- | --- |
| Engineer can update title, description, priority, or status. | Prefilled form and partial PATCH; verify each field independently, combined edits, cancel, and permitted/rejected status transitions. |
| Valid changes are saved to the database. | Transactional update; verify changed columns and unchanged omitted columns with an isolated PostgreSQL integration test. |
| Invalid or incomplete required fields are prevented. | Test empty request, nulls, whitespace, exact length boundaries, wrong types, unknown fields, invalid enums, and mixed valid/invalid fields. Rejected requests must leave the entire case unchanged. |
| Updated information appears when reopened. | Save, close, and fetch again through the API; confirm the UI renders persisted values after refresh. Include fallback and Kong routing checks. |
| System records the last update. | Verify timezone-aware `updated_at`, preserved `created_at`, and no timestamp change after rejection or cancellation. Verify update and audit rollback together. |

Also verify accessible error/success feedback, duplicate-submit protection, uncertain network outcomes, unknown case IDs, and authorization once its role policy is implemented. Use mocked persistence for unit tests; mark live database checks as integration tests and run them against a disposable test database.

## Implementation handoff and remaining decisions

- **SCRUM-18:** retain the current field validation and partial-update contract; implement the agreed status restrictions and verified authorization without bypassing approval.
- **SCRUM-19:** use one persistence path with atomic audit/timestamp writes; preserve PostgreSQL behavior during any consolidation.
- **SCRUM-20:** integrate the editor into the current details page, add PATCH fallback, send `description` and `critical`, display `updated_at`, and preserve assignment/diagnosis functionality.
- **SCRUM-21:** cover the acceptance matrix above and both allowed and rejected status transitions.
- **Team decisions:** confirm the proposed status policy, approval invalidation rules, and the verified role/permission mapping. Optimistic concurrency and richer before/after history are possible later improvements, not additional SCRUM-17 requirements.

The document covers SCRUM-17's five requested design areas. Completion of this design does not mark the parent story or the implementation gaps above as complete.
