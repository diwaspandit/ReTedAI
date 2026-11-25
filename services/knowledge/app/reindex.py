"""Chunk and embed documents that have no chunks, e.g. after the SCRUM-76 schema upgrade.

Run with `docker compose run --rm knowledge python -m app.reindex`. Safe to rerun:
documents that already have chunks are skipped.
"""

import sys

from .db import KnowledgeStoreUnavailable, repository
from .embeddings import EmbeddingUnavailable


def main() -> int:
    try:
        count = repository.reindex_missing()
    except (EmbeddingUnavailable, KnowledgeStoreUnavailable) as error:
        print(f"Reindex failed, nothing was stored: {error}", file=sys.stderr)
        return 1
    print(f"Indexed {count} document(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
