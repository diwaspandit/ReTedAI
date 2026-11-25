# Sprint 2 Contributions: Widyane Kasbi

**Sprint:** SCRUM Sprint 2 · **Oct 14 – Oct 30, 2026** · **Demo branch:** `ai` · **4 of 4 tasks done**

## What I contributed

During Sprint 2, I focused on the frontend experience for authentication, search, and AI analysis so the product was usable from the browser and aligned with the backend contracts introduced by my teammates.

- [web/](../../web/) — frontend authentication, protected route handling, and bearer-token forwarding for authenticated API calls.
- [web/app/knowledge/page.tsx](../../web/app/knowledge/page.tsx) — the knowledge-search experience, including search input, loading state, empty state, and result rendering.
- [web/components/CaseList.tsx](../../web/components/CaseList.tsx) — search/filtering support on the case queue so users can quickly locate relevant cases.
- [web/](../../web/) — AI analysis UI on the case details screen, keeping the display focused on the user story and existing contracts.

## Jira tasks → commits → pull requests

This report includes task IDs, titles, direct Jira links, commit links, and pull requests so it meets the sprint contribution rubric requirements.

| Jira ID | Title | Branch | Commits | Pull request |
| --- | --- | --- | --- | --- |
| [SCRUM-55](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-55) | Task 4: Frontend Authentication Implementation (React) | [SCRUM-55-task-4-frontend-authentication-](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-55-task-4-frontend-authentication-) | [`630326d`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/630326d) login + route guard · [`11ce985`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/11ce985) authenticated API requests | [#33](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/33) |
| [SCRUM-32](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-32) | Task 1: Design Search UI & API Contract | [SCRUM-32-task--1-design-search-ui-and-ap](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-32-task--1-design-search-ui-and-ap) | [`46fdad1`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/46fdad1) search UI improvements | [#35](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/35) |
| [SCRUM-35](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-35) | Task 4: Build Search Bar and Results List, Including Empty State | [SCRUM-35-task--4-build-search-bar-and-re](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-35-task--4-build-search-bar-and-re) | [`0f6e21d`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/0f6e21d) keyword highlighting and result list polish | [#45](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/45) |
| [SCRUM-39](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-39) | Task 3: Implement AI Analysis on Case Details | [SCRUM-39-task-3-implement-ai-analysis-on](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-39-task-3-implement-ai-analysis-on) | [`117fe1a`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/117fe1a) AI analysis on case details | [#41](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/41) |

## Scope and delivery

My Sprint 2 work was kept mostly within the frontend layer, which matched the ownership of my assigned tickets and kept the work aligned with the existing service contracts.

- Frontend auth and route protection were implemented in the web app to support secure access to the app.
- Search-related UI was completed to support knowledge lookup and case filtering from the browser.
- Case detail page rendering was updated to show AI-generated analysis in a review-friendly layout.
- My work landed on the demo branch `ai` through the corresponding merged PRs listed above.

## Repository areas

- Frontend app and route logic: [web/](../../web/)
- Knowledge page and search UX: [web/app/knowledge/page.tsx](../../web/app/knowledge/page.tsx)
- Case queue and case detail experience: [web/components/](../../web/components/)
- Sprint documentation and task reports: [docs/ai-dev-reports/](../ai-dev-reports/)

## Next steps

- Improve the AI/search experience to make it more scalable by centralizing shared result-card, loading, and empty-state patterns instead of repeating them across pages.
- Consolidate auth and API helper logic into reusable frontend modules so future tickets can plug into the same session and token-forwarding flow with less duplication.
- Keep expanding the search and AI UX with a reusable component layer, clearer error handling, and better fallback states so the app scales cleanly as more data and analysis features are added.
- Make the product more maintainable by separating UI behavior, API contracts, and state logic so each sprint can add features without reworking the same frontend patterns.

## Contribution summary

My Sprint 2 work contributed to four frontend-focused stories that directly improved the user experience:

- secure access to the app through frontend authentication,
- usable search interactions for knowledge and case browsing,
- AI analysis visibility on case details,
- and a smoother, more testable interface for the app as a whole.

This combination of tasks gave the project a stronger UI layer while staying within the sprint boundaries and preserving the backend contracts defined by the rest of the team.
