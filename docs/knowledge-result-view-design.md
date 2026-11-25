# Knowledge result view

## Wireframe

```text
Search workspace
[ Keywords __________________________ ] [ Source type ] [ Search ]

Search results (N)
┌──────────────────────────────────────────────────────────────┐
│ [Source]                                      Relevance 0.00 │
│ Result title                                                 │
│ Search snippet…                                              │
│ ID: …                                         [Open result]  │
└──────────────────────────────────────────────────────────────┘

When opened, replace the list with:
[← Back to search results]
┌──────────────────────────────────────────────────────────────┐
│ [Source]                                      Relevance 0.00 │
│ Result title                                                 │
│ Full result content                                          │
│ ID: …                                                        │
└──────────────────────────────────────────────────────────────┘
```

Reuse the existing result-card styling for the full-result view. The wireframe
suggests keeping this on the same page; Widyane will decide the routing approach.

## Opening and returning

- “Open result” selects that result and shows its full `content` in the same
  card treatment. Move keyboard focus to the result title when it opens. Keep
  the query and result list available while it is open.
- “Back to search results” restores the list without searching again and returns
  keyboard focus to the “Open result” control for the result that was viewed.
- Track the opened result so focus can be restored after either view renders.

## Checks for Widyane

- Search, open a result, and verify its full content is shown in the reused card
  style.
- Return and confirm the query and result list are unchanged (no refetch).
- Open with the keyboard and verify focus moves to the result title; return and
  verify focus moves to that result’s original opener.
- Confirm results without content or an empty result list do not expose a
  broken detail or return interaction.
