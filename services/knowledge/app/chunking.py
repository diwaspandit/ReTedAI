import re

# Roughly 500 tokens: small enough that one chunk is about one topic, large enough to keep its context.
CHUNK_MAX_CHARS = 2000

# Coarsest first: paragraphs, then lines, then sentences, then words. Each split
# joins its pieces back with the same kind of separator, so formatting survives.
_SEPARATORS = [
    (re.compile(r"\n\s*\n"), "\n\n"),
    (re.compile(r"\n"), "\n"),
    (re.compile(r"(?<=[.!?])\s+"), " "),
    (re.compile(r"\s+"), " "),
]
_HEADING = re.compile(r"^#{1,6}\s")


def split_into_chunks(text: str, max_chars: int = CHUNK_MAX_CHARS) -> list[str]:
    """Split text into chunks of at most max_chars, cutting at the coarsest boundary that fits."""
    text = text.strip()
    if not text:
        return []
    return _split(text, max_chars, 0)


def _split(text: str, max_chars: int, level: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    if level == len(_SEPARATORS):
        # One unbroken run longer than a chunk, such as a long token or URL.
        return [text[start : start + max_chars] for start in range(0, len(text), max_chars)]
    pattern, joiner = _SEPARATORS[level]
    parts = [part.strip() for part in pattern.split(text) if part.strip()]
    if level == 0:
        parts = _attach_headings(parts)
    pieces = [piece for part in parts for piece in _split(part, max_chars, level + 1)]
    return _pack(pieces, joiner, max_chars)


def _attach_headings(paragraphs: list[str]) -> list[str]:
    """Keep a heading with the paragraph after it, so no chunk ends on a bare heading."""
    merged: list[str] = []
    pending = ""
    for paragraph in paragraphs:
        if _HEADING.match(paragraph) and "\n" not in paragraph:
            pending = f"{pending}\n\n{paragraph}" if pending else paragraph
            continue
        merged.append(f"{pending}\n\n{paragraph}" if pending else paragraph)
        pending = ""
    if pending:
        merged.append(pending)
    return merged


def _pack(pieces: list[str], joiner: str, max_chars: int) -> list[str]:
    """Join neighbouring pieces while they fit, so chunks are as full as their boundaries allow."""
    chunks: list[str] = []
    current = ""
    for piece in pieces:
        candidate = f"{current}{joiner}{piece}" if current else piece
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = piece
    if current:
        chunks.append(current)
    return chunks
