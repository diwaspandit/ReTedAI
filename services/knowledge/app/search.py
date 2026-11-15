import html

from .db import MARK_END, MARK_START, SEARCH_LIMIT, SEARCH_RANKING, Ranking, repository
from .models import SearchResult

# ts_headline limits words, not characters; a long URL or log line would still overflow a result card.
SNIPPET_MAX_CHARS = 240


def format_snippet(raw: str) -> str:
    """Cap the snippet at SNIPPET_MAX_CHARS visible characters, then escape it, keeping only <mark>."""
    kept: list[str] = []
    visible = 0
    truncated = False
    for character in raw:
        if character not in (MARK_START, MARK_END):
            if visible == SNIPPET_MAX_CHARS:
                truncated = True
                break
            visible += 1
        kept.append(character)
    text = "".join(kept)

    if truncated:
        # Cut at the last word boundary and close a highlight left open by the cut.
        if " " in text:
            text = text[: text.rfind(" ")]
        else:
            text = text[:-1]  # one long word: make room for the ellipsis
        if text.count(MARK_START) > text.count(MARK_END):
            text += MARK_END
        text = text.rstrip() + "…"

    text = text.replace(MARK_START + MARK_END, "")
    return html.escape(text).replace(MARK_START, "<mark>").replace(MARK_END, "</mark>")


def search(
    query: str,
    roles: list[str],
    limit: int = SEARCH_LIMIT,
    *,
    offset: int = 0,
    ranking: Ranking = SEARCH_RANKING,
    exclude_source_ref: str | None = None,
) -> tuple[list[SearchResult], bool]:
    """Return the results and whether matching by meaning ran (False: words only)."""
    rows, by_meaning = repository.search(
        query, roles, limit, offset=offset, ranking=ranking, exclude_source_ref=exclude_source_ref
    )
    results = [
        SearchResult(
            id=str(row["id"]),
            type=row["source_type"],
            title=row["title"],
            snippet=format_snippet(row["snippet"]),
            content=row["content"],
            chunk=row["chunk"],
            source_ref=row["source_ref"],
            score=row["score"],
        )
        for row in rows
    ]
    return results, by_meaning
