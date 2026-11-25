# Sprint 2 Contributions: Ruben Luna Tienda

**Sprint:** SCRUM Sprint 2 · **Oct 14 – Oct 30, 2026** · **Demo branch:** `ai` · **4 Sprint 2 tasks merged, 12 story points**

## What I contributed

I designed the AI analysis and authentication flows and connected the case details page to saved AI analysis.

- [AI case analysis workflow](../../services/ai/docs/case-analysis-workflow.md) and [API contracts](../api-contracts.md) — documented the request from case details, the context sent for analysis, and the response format for possible causes and troubleshooting steps.
- [Authentication flow](../../services/auth/docs/authentication-flow.md) — documented Keycloak sign-in and how protected requests carry and validate access tokens.
- [Analysis schemas](../../services/ai/app/schemas.py) and [error alert](../../web/components/AnalysisError.tsx) — added validation for blank causes and recommendations and a reusable alert for analysis errors.
- [AI analysis panel](../../web/components/AIAnalysisPanel.tsx) — connected case details to the saved-analysis endpoint and displayed the timestamp, with separate states for no saved analysis and a failed request.

## Jira tasks → commits → pull requests

| Jira ID | Title | Branch | Commits | Pull request |
| --- | --- | --- | --- | --- |
| [SCRUM-37](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-37) | Design the AI Case Analysis Flow | [`SCRUM-37-task-1-design-ai-case-analysis-flow`](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-37-task-1-design-ai-case-analysis-flow) | [`3bd9232`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/3bd9232b6a58e9eb027ed2c8a2ade1e2cbc9e203) workflow and API contract · [`ed1cd31`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/ed1cd319b8e48cb1d0209ecddfbcb192f4acd3e3) reports | [#31](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/31) |
| [SCRUM-52](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-52) | Design the Authentication Flow | [`SCRUM-52-task-1-authentication-flow-design`](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-52-task-1-authentication-flow-design) | [`7b39440`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/7b39440bf68727739e252344656b7788f6a5bbea) authentication flow · [`d0529ff`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/d0529ff71743ada4b3a274ad592bbcbf0d1504a6) reports | [#32](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/32) |
| [SCRUM-40](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-40) | Implement AI Failure and Error Handling | [`SCRUM-40-task-4-implement-ai-failure-and-error-handling`](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-40-task-4-implement-ai-failure-and-error-handling) | [`6317654`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/63176546b7ac5d521251d48faa080e3b628e4548) error component · [`e1ca59c`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/e1ca59c592f7062e3775578d2fbd4482ebc6553e) response validation · [`abd680d`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/abd680d23641876b8eb752d4e61a95c7f8abb5ca) panel placeholder | [#39](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/39) |
| [SCRUM-25](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-25) | Display Stored Analysis and Timestamp on Case Details | [`SCRUM-25-task--4-display-stored-analysis-timestamp-case-detail-view`](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-25-task--4-display-stored-analysis-timestamp-case-detail-view) | [`57dbdd0`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/57dbdd0cad9581a6d18d0658373087b44f53c224) saved analysis · [`82eeedd`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/82eeedd516a4532f8c2dc830252156dd8c1a37e7) timestamp · [`6a42c76`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/6a42c7600fc1da5a5a11f938082e38f25f25a09e) proxy route · [`9b4c01e`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/9b4c01e94ef45d6c6d0d96dc85ec1c001ac5578f) loading and error state · [`a526bea`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/a526bead5a6f2263ef3228be5ab6f896e53abaf4) reports | [#44](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/44) |

## Follow-up: SCRUM-72 frontend authentication

[SCRUM-72](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-72) restored the frontend Keycloak modules, connected browser requests and API proxies to bearer-token forwarding, and removed obsolete development auth routes. It merged on Nov 3 in [PR #48](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/48). Smith's layout fix landed separately in [PR #49](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/49).

## Commit structure

I kept the workflow documents separate from the AI development reports. Implementation commits separated response validation, UI behavior, and API routing.

| Contribution | How it fits into the workflow |
| --- | --- |
| Oct 17 — SCRUM-37 analysis contract | Defines the request and response shared by the case details page and AI service. |
| Oct 17 — SCRUM-52 authentication design | Defines how the browser obtains a token and how services validate it. |
| Oct 24 — SCRUM-40 analysis validation and error alert | Rejects blank analysis output and provides a place to display errors. |
| Oct 29 — SCRUM-25 saved analysis and timestamp | Shows the latest stored analysis when the case details page opens. |

## Repository structure

My changes span [services/ai/](../../services/ai/) for analysis design and validation, [services/auth/](../../services/auth/) for authentication design, [web/](../../web/) for case details and API integration, and [docs/ai-dev-reports/](../ai-dev-reports/) for development reports.

## Demo branch

All four Sprint 2 contributions merged into `ai` through the PRs listed above.

## Workload comparison

My Sprint 2 allocation was four tasks and 12 story points, tied for the highest allocation on the team. All four sprint PRs merged by Oct 29.

## Verification

The local `ai` history contains all four Sprint 2 squash commits. Their commit dates fall within the sprint window.

## Note on scope

SCRUM-37 and SCRUM-52 defined the workflows. SCRUM-40 covered output validation and the error alert. SCRUM-25 retrieved and displayed saved analysis on case details.

## Next steps (Sprint 3)

- **Authentication** — verify sign-in, protected case access, and sign-out through the demo gateway.
- **AI analysis** — verify saved analysis retrieval and timestamps with seeded cases, including cases without saved analysis.
- **Database setup** — document how to apply missing schema scripts to existing local volumes while preserving their data.
