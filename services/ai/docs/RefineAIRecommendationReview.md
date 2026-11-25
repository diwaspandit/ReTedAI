# SCRUM-42: AI Recommendation Review

## Purpose and scope

This is a design-only refinement for the existing AI Analysis experience on Case
Details. It keeps the current causes, numbered troubleshooting steps, and
generation timestamp. It does not add an approval workflow, execute
recommendations, or require new AI-service behavior.

The goal is to help an engineer review suggestions alongside the related
knowledge results planned by SCRUM-77, while making clear that suggestions are
not confirmed solutions.

## Existing experience

- `web/components/AIAnalysisPanel.tsx` loads the latest saved analysis when the
  case opens; its read request does not generate a new analysis.
- The panel displays possible causes, numbered recommendations, and
  `generated_at`.
- A result with `source_model: "local"` already has a generic-guidance note.
- The panel's **Analyze with AI** / **Re-analyze** button starts a generation.
- `web/app/cases/[id]/page.tsx` currently places AI Analysis before assignment
  and the diagnosis panel. The SCRUM-77 related-knowledge results are not yet
  integrated in this page snapshot.
- `web/components/DiagnosisPanel.tsx` is a separate section with an
  **Approve diagnosis** control. Its action approves the case diagnosis; it
  does not approve an AI recommendation or execute a troubleshooting step.

## Annotated wireframe

```text
CASE DETAILS
  Case title, description, priority

  [Related knowledge results — SCRUM-77]
    Existing runbooks / past-case results
    Their loading, empty, and error states belong to SCRUM-77.

  [AI ANALYSIS — recommendations for review]
    Possible causes
      • Existing cause 1
      • Existing cause 2
    Recommended troubleshooting steps
      1. Existing step 1
      2. Existing step 2
    Last analyzed: <existing generation timestamp>
    [Re-analyze]
    NOTE: Suggestions only — not confirmed solutions; no action was taken.

  [Case diagnosis — separate approval section]
    <the case diagnosis text, or the existing empty-diagnosis message>
    [Approve this case diagnosis]
    Approval applies only to the diagnosis shown above. It does not approve
    AI Analysis recommendations and does not execute any steps.

  [Other existing case details and timeline]
```

The key placement requirement is that AI Analysis follows the related
knowledge results on the case page. Keep AI Analysis and diagnosis approval
visually separate, with separate headings and explanatory text. Do not put an
approval control in AI Analysis. If the existing diagnosis approval control is
kept, identify the diagnosis it applies to in its label or adjacent copy.

## Recommendation presentation

- Preserve the existing causes, ordered troubleshooting steps, and the
  `generated_at` timestamp. Keep the current timestamp display; label it
  **Last analyzed**.
- For a provider-generated result, show a compact **AI-generated
  recommendations — unverified** label. Retain the possible-causes and
  troubleshooting-step headings so the existing content remains recognizable.
- For `source_model: "local"`, show **Generic local guidance — not AI
  generated** prominently instead. Do not describe this content as a model
  recommendation.
- In either case, state once that recommendations are suggestions, not
  confirmed solutions, and that viewing them does not approve or execute
  anything.
- Do not add a per-step approval button, execution control, or extra workflow.

## Required UI states

| State | Minimal presentation and behavior |
| --- | --- |
| Loading saved analysis | Keep the panel heading visible and show a short loading status. Do not show the no-analysis message while the saved-analysis request is pending. |
| No saved analysis | Say **No analysis yet** and explain that **Analyze with AI** creates one. Do not suggest the case has no possible causes or confirmed solution. |
| Saved-analysis retrieval failure | Show a clear message that the saved analysis could not be loaded and offer **Retry**. Do not present this as an empty result. If the engineer chooses to generate an analysis, make that a separate, explicit action. |
| Generating or re-generating | Show **Generating analysis…** and disable the generation button while the request is active. Keep any previously saved result visible and marked as the last saved analysis until a new result succeeds. |
| Generation failure | Explain that a new analysis could not be generated. Preserve and continue to label the prior saved result, if present; otherwise retain the no-saved-analysis state and allow retry. |
| Generation succeeds | Replace the displayed analysis with the newly returned result, update **Last analyzed**, and show the correct AI-generated or local-guidance label. |

If SCRUM-77's knowledge search fails, its results section should show that
failure independently. It should not be represented as an AI Analysis failure;
the existing analysis panel can still load or generate using its own service
behavior.

## Relationship to diagnosis approval

AI Analysis is advisory material for an engineer to consider. It is not the
case diagnosis field and has no approval state. The separate diagnosis panel
displays the case diagnosis and owns the existing **Approve diagnosis** action.

Use explicit copy such as **Approve this case diagnosis** and **This approves
only the diagnosis shown here; it does not approve or run the AI
recommendations.** Do not imply that diagnosis approval means a recommended
troubleshooting step was completed. This is a clarification of the existing
control, not a new approval workflow.

## Navigation and return behavior

- Leaving the case does not approve or execute recommendations, and does not
  require a confirmation prompt.
- On returning to the case, load the current case and request its latest saved
  analysis again. Show the saved result and its original generation timestamp;
  returning to the page must not trigger a new generation.
- Generate or replace an analysis only after an explicit **Analyze with AI** or
  **Re-analyze** action. A successful run becomes the latest saved result.
- If the saved-analysis request fails on return, use the retrieval-failure
  state above rather than claiming there is no saved analysis.

## Handoff guidance

### SCRUM-44: AI panel implementation

Keep the change within the existing panel and case-detail composition:

1. Position the AI Analysis panel after SCRUM-77's related-knowledge results.
2. Keep the current causes, ordered steps, and timestamp.
3. Make provider-generated and `local` fallback content unmistakably
   different.
4. Implement the loading, empty, retrieval-error, and regeneration behavior in
   the state table without adding an approval or execution flow.
5. Keep knowledge-search errors owned by the SCRUM-77 section.

### SCRUM-45: navigation

Returning to a case should reload the latest saved analysis without calling
generation. Preserve its timestamp. Do not add navigation prompts or make
viewing recommendations change case approval or action state.

## Suggested acceptance check

An engineer can tell whether displayed guidance came from an AI provider or
the local fallback; can distinguish a suggestion from a confirmed solution;
can understand loading, empty, retrieval-failure, and regeneration states; and
can identify that the separate approval control applies only to the displayed
case diagnosis. Leaving and revisiting the case does not generate, approve, or
execute anything.
