import hashlib
import os
from array import array
from collections import OrderedDict
from threading import Lock

from openai import OpenAI, OpenAIError

from .redaction import redact

# Stored vectors only compare with vectors from the same model and size, so these are
# not settings: changing either means a schema change and re-embedding every chunk.
EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_DIMENSIONS = 1536
# Indexing documents: a slow provider fails the upload with 503 rather than hanging it.
EMBEDDING_TIMEOUT_SECONDS = 10
EMBEDDING_MAX_RETRIES = 1
# A search query gets less: the AI service waits only 3 seconds for case search, which also
# reads the case, so a slow provider must fall back to word matching inside that, not be cut off.
QUERY_EMBEDDING_TIMEOUT_SECONDS = 2
QUERY_EMBEDDING_MAX_RETRIES = 0
# Well under the API's 2,048-input limit; ~2,000-character chunks keep each request small.
EMBEDDING_BATCH_SIZE = 100
# Query vectors kept in memory: at 32-bit floats (pgvector's own precision) each is ~6 KB,
# so 1,000 entries stay around 6 MB per process.
QUERY_CACHE_SIZE = 1000


class EmbeddingUnavailable(Exception):
    """The provider is unconfigured, unreachable, or returned something unusable."""


def content_hash(text: str) -> str:
    """SHA-256 of the redacted text: the exact input the provider sees, so equal hashes mean equal vectors."""
    return hashlib.sha256(redact(text).encode("utf-8")).hexdigest()


def embed_texts(
    texts: list[str],
    *,
    timeout: float = EMBEDDING_TIMEOUT_SECONDS,
    max_retries: int = EMBEDDING_MAX_RETRIES,
) -> list[list[float]]:
    """Return one OpenAI embedding per text, in order. Each text is redacted before it is sent."""
    # The only way text leaves the service for the provider, so nothing is sent unredacted.
    if not texts:
        return []
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise EmbeddingUnavailable("OPENAI_API_KEY is not set")
    redacted = [redact(text) for text in texts]
    if any(not text.strip() for text in redacted):
        raise ValueError("cannot embed empty text")

    vectors: list[list[float]] = []
    try:
        with OpenAI(api_key=api_key, timeout=timeout, max_retries=max_retries) as client:
            for start in range(0, len(redacted), EMBEDDING_BATCH_SIZE):
                batch = redacted[start : start + EMBEDDING_BATCH_SIZE]
                response = client.embeddings.create(
                    model=EMBEDDING_MODEL, input=batch, dimensions=EMBEDDING_DIMENSIONS
                )
                # The API may return items out of order; index says which input each belongs to.
                ordered = sorted(response.data, key=lambda item: item.index)
                if len(ordered) != len(batch):
                    raise EmbeddingUnavailable("provider returned the wrong number of embeddings")
                vectors.extend(item.embedding for item in ordered)
    except OpenAIError as error:
        raise EmbeddingUnavailable(str(error)) from error

    if any(len(vector) != EMBEDDING_DIMENSIONS for vector in vectors):
        raise EmbeddingUnavailable("provider returned embeddings of the wrong size")
    return vectors


class _QueryVectorCache:
    """Least-recently-used vectors for search queries, keyed by model and content hash.

    It holds vectors only: every request still re-reads the case as the caller and filters
    documents by the caller's current roles, so a cached entry can never widen access.
    Each process keeps its own copy, so several replicas stay correct and just warm up
    separately; a shared cache of ranked results is SCRUM-83.
    """

    def __init__(self, size: int) -> None:
        self._size = size
        self._entries: OrderedDict[tuple[str, str], array] = OrderedDict()
        self._lock = Lock()  # sync FastAPI routes run in a thread pool

    def get(self, key: tuple[str, str]) -> list[float] | None:
        with self._lock:
            vector = self._entries.get(key)
            if vector is None:
                return None
            self._entries.move_to_end(key)
            return vector.tolist()

    def put(self, key: tuple[str, str], vector: list[float]) -> None:
        with self._lock:
            self._entries[key] = array("f", vector)
            self._entries.move_to_end(key)
            while len(self._entries) > self._size:
                self._entries.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()


query_cache = _QueryVectorCache(QUERY_CACHE_SIZE)


def embed_query(text: str) -> list[float]:
    """Embed a search query, reusing the vector for text already seen with this model.

    Failures are not cached, so the next request tries the provider again.
    """
    key = (EMBEDDING_MODEL, content_hash(text))
    vector = query_cache.get(key)
    if vector is None:
        vector = embed_texts(
            [text], timeout=QUERY_EMBEDDING_TIMEOUT_SECONDS, max_retries=QUERY_EMBEDDING_MAX_RETRIES
        )[0]
        query_cache.put(key, vector)
    return vector
