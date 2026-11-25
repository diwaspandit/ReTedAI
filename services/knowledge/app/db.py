import json
import logging
import os
from dataclasses import dataclass
from uuid import UUID, uuid4

from psycopg import Error
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .chunking import split_into_chunks
from .embeddings import EMBEDDING_MODEL, EmbeddingUnavailable, content_hash, embed_query, embed_texts
from .models import Chunk, Document, SourceType



@dataclass(frozen=True)
class Ranking:
    """How candidates are chosen and scored: keyword_weight × keyword rank + vector_weight × vector score.

    min_keyword_score: a word match must rank at least this to qualify on words alone.
    meaning_required: when matching by meaning ran, only documents passing MIN_VECTOR_SCORE
    qualify; word rank then only orders them. Ignored in keyword fallback, where words are all there is.
    """

    keyword_weight: float
    vector_weight: float
    min_keyword_score: float = 0.0
    meaning_required: bool = False


# /search: the SCRUM-34 decision, so a typed word match still outranks a match by meaning alone.
SEARCH_RANKING = Ranking(keyword_weight=0.9, vector_weight=0.1)

# ts_headline marks matches with these; search.py escapes the snippet and turns them into <mark>.
MARK_START = "\x01"
MARK_END = "\x02"
HEADLINE_OPTIONS = (
    f'StartSel="{MARK_START}", StopSel="{MARK_END}", '
    'MaxWords=35, MinWords=15, ShortWord=3, MaxFragments=2, FragmentDelimiter=" … "'
)

SEARCH_LIMIT = 10

# A document with no shared word still matches when its closest chunk scores at least
# this (1 - cosine distance / 2, so 0.65 is cosine 0.30). Measured on the seed data with
# text-embedding-3-small: paraphrases of a runbook scored 0.64-0.72 and unrelated
# queries 0.55-0.64, so weak matches are dropped rather than returned to fill the list.
MIN_VECTOR_SCORE = 0.65

# Any query word may match: plainto_tsquery joins words with &, so swap it for |.
# A document is a candidate when it shares a word with the query or its closest chunk
# passes MIN_VECTOR_SCORE; each appears once, scored and snippeted by that closest chunk,
# which is also returned so callers can use the matching part instead of the whole document.
# A NULL vector (provider unavailable) leaves keyword matching alone and picks each document's
# best word-matching chunk instead (the CASE skips that work when there is a vector). A Ranking may raise
# min_keyword_score or require meaning, and callers may exclude one source_ref. A query of only
# stop words has no words to match and no meaning to search, so it returns nothing.
# Ties on the rounded score: runbooks first, then newest, then id, so the order never changes between calls.
_SEARCH_SQL = """
    WITH q AS (
        SELECT replace(plainto_tsquery('english', %(q)s)::text, '&', '|')::tsquery AS tsq
    ),
    best_chunks AS (
        SELECT DISTINCT ON (c.document_id) c.document_id, c.content,
               1 - (c.embedding <=> %(vector)s::vector) / 2 AS vector_score
        FROM knowledge_svc.chunks c
        CROSS JOIN q
        WHERE c.embedding_model = %(model)s  -- vectors from another model are not comparable
        ORDER BY c.document_id, c.embedding <=> %(vector)s::vector,
                 CASE WHEN %(vector)s::vector IS NULL
                      THEN ts_rank_cd(to_tsvector('english', c.content), q.tsq, 32) END DESC NULLS LAST,
                 c.position
    ),
    matches AS (
        SELECT d.id, d.source_type, d.source_ref, d.title, d.content, d.updated_at,
               ts_rank_cd(d.search_tsv, q.tsq, 32) AS keyword_score,
               b.vector_score, b.content AS chunk_content
        FROM knowledge_svc.documents d
        CROSS JOIN q
        LEFT JOIN best_chunks b ON b.document_id = d.id
        WHERE numnode(q.tsq) > 0
          AND d.allowed_roles && %(roles)s::text[]
          AND (%(exclude_source_ref)s::text IS NULL OR d.source_ref IS DISTINCT FROM %(exclude_source_ref)s::text)
          AND ((NOT %(meaning_required)s AND d.search_tsv @@ q.tsq
                AND ts_rank_cd(d.search_tsv, q.tsq, 32) >= %(min_keyword_score)s)
               OR b.vector_score >= %(min_vector_score)s)
    )
    SELECT m.id, m.source_type, m.source_ref, m.title, m.content,
           coalesce(m.chunk_content, m.content) AS chunk,
           ts_headline('english', translate(coalesce(m.chunk_content, m.content), %(marks)s, ''),
                       q.tsq, %(options)s) AS snippet,
           round((%(keyword_weight)s * m.keyword_score
                  + %(vector_weight)s * coalesce(m.vector_score, 0))::numeric, 4)::float AS score
    FROM matches m
    CROSS JOIN q
    ORDER BY score DESC,
             CASE m.source_type WHEN 'runbook' THEN 0 WHEN 'past_case' THEN 1 ELSE 2 END,
             m.updated_at DESC,
             m.id
    LIMIT %(limit)s
    OFFSET %(offset)s
"""


# A fingerprint of everything that can change a search result, read from the data itself
# so no write path has to remember to bump it (SCRUM-83). Chunk content_hash covers the
# embedded text, so edits and re-embeds move it even when the chunk count does not;
# updated_at alone is not enough, as no trigger sets it on UPDATE. Summing per-row hashes
# is one pass over each table with no sort.
_INDEX_VERSION_SQL = """
    SELECT
        (SELECT count(*) FROM knowledge_svc.documents) AS documents,
        (SELECT coalesce(sum(hashtextextended(
                    id::text || '|' || source_type || '|' || allowed_roles::text || '|' || updated_at::text, 0
                )), 0)
         FROM knowledge_svc.documents) AS documents_digest,
        (SELECT count(*) FROM knowledge_svc.chunks) AS chunks,
        (SELECT coalesce(sum(hashtextextended(document_id::text || '|' || content_hash, 0)), 0)
         FROM knowledge_svc.chunks) AS chunks_digest
"""


logger = logging.getLogger(__name__)


class KnowledgeStoreUnavailable(Exception):
    pass


def _vector_literal(vector: list[float]) -> str:
    return "[" + ",".join(str(value) for value in vector) + "]"


def _embedding_input(title: str, chunk: str) -> str:
    """The text embedded for a chunk: the title gives a chunk from deep in a document its context."""
    return f"{title}\n\n{chunk}"


def _insert_chunks(
    connection, document_id: str, chunks: list[str], vectors: list[list[float]], hashes: list[str]
) -> None:
    for position, (chunk, vector, digest) in enumerate(zip(chunks, vectors, hashes)):
        connection.execute(
            """
            INSERT INTO knowledge_svc.chunks
                (id, document_id, position, content, embedding, embedding_model, content_hash)
            VALUES (%s, %s, %s, %s, %s::vector, %s, %s)
            """,
            (str(uuid4()), document_id, position, chunk, _vector_literal(vector), EMBEDDING_MODEL, digest),
        )


class KnowledgeRepository:
    """Documents and chunks in the knowledge_svc schema."""

    def _embed_reusing(self, texts: list[str]) -> tuple[list[list[float]], list[str]]:
        """Embed texts, reusing the stored vector of any text already embedded with this model."""
        hashes = [content_hash(text) for text in texts]
        try:
            with self._get_pool().connection() as connection:
                rows = connection.execute(
                    """
                    SELECT DISTINCT ON (content_hash) content_hash, embedding::text AS embedding
                    FROM knowledge_svc.chunks
                    WHERE embedding_model = %s AND content_hash = ANY(%s)
                    """,
                    (EMBEDDING_MODEL, list(set(hashes))),
                ).fetchall()
        except Error as error:
            raise KnowledgeStoreUnavailable(str(error)) from error
        stored = {row["content_hash"]: json.loads(row["embedding"]) for row in rows}
        # Only texts never embedded before go to the provider, each distinct text once.
        missing = list(dict.fromkeys(digest for digest in hashes if digest not in stored))
        if missing:
            text_by_hash = dict(zip(hashes, texts))
            stored.update(zip(missing, embed_texts([text_by_hash[digest] for digest in missing])))
        return [stored[digest] for digest in hashes], hashes

    def __init__(self) -> None:
        self._pool: ConnectionPool | None = None

    def _get_pool(self) -> ConnectionPool:
        if self._pool is None:
            self._pool = ConnectionPool(
                conninfo=os.environ["DATABASE_URL"],
                kwargs={"row_factory": dict_row},
                min_size=1,
                max_size=5,
                check=ConnectionPool.check_connection,
            )
        return self._pool

    def add(
        self, title: str, content: str, source_type: SourceType, source_ref: str | None = None
    ) -> Document:
        document_id = str(uuid4())
        chunks = split_into_chunks(content)
        # Raises EmbeddingUnavailable before anything is written, so no document is stored without vectors.
        vectors, hashes = self._embed_reusing([_embedding_input(title, chunk) for chunk in chunks])
        try:
            # One transaction: a document is never stored without all its chunks.
            with self._get_pool().connection() as connection:
                connection.execute(
                    """
                    INSERT INTO knowledge_svc.documents (id, source_type, source_ref, title, content)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (document_id, source_type, source_ref, title, content),
                )
                _insert_chunks(connection, document_id, chunks, vectors, hashes)
        except Error as error:
            raise KnowledgeStoreUnavailable(str(error)) from error
        return Document(
            id=document_id,
            source_type=source_type,
            source_ref=source_ref,
            title=title,
            content=content,
            chunks=[Chunk(content=chunk, vector=vector) for chunk, vector in zip(chunks, vectors)],
        )

    def find_by_source(self, source_type: SourceType, source_ref: str) -> dict | None:
        """The document this source already has, if any. Its identity, not its id."""
        try:
            with self._get_pool().connection() as connection:
                return connection.execute(
                    """
                    SELECT id::text AS id, title, content
                    FROM knowledge_svc.documents
                    WHERE source_type = %s AND source_ref = %s
                    """,
                    (source_type, source_ref),
                ).fetchone()
        except Error as error:
            raise KnowledgeStoreUnavailable(str(error)) from error

    def upsert_by_source(
        self, title: str, content: str, source_type: SourceType, source_ref: str
    ) -> tuple[Document, bool]:
        """Create or update the one document for this source. Returns (document, created).

        An unchanged title and content writes nothing at all. That is not only a saved
        round trip: no write means index_version does not move, so cached search results
        stay valid, and no text is sent to the embedding provider. It is what makes a
        retried import free.
        """
        existing = self.find_by_source(source_type, source_ref)
        if existing is None:
            return self.add(title, content, source_type, source_ref), True

        document_id = existing["id"]
        if existing["title"] == title and existing["content"] == content:
            return (
                Document(
                    id=document_id,
                    source_type=source_type,
                    source_ref=source_ref,
                    title=title,
                    content=content,
                    chunks=self._stored_chunks(document_id),
                ),
                False,
            )

        chunks = split_into_chunks(content)
        # Before the transaction, as in add(): a document is never left without vectors.
        # The title is part of every chunk's embedding input, so a title-only edit still
        # re-embeds; unchanged chunk text is reused from the store rather than re-sent.
        vectors, hashes = self._embed_reusing([_embedding_input(title, chunk) for chunk in chunks])
        try:
            with self._get_pool().connection() as connection:
                with connection.transaction():
                    connection.execute(
                        """
                        UPDATE knowledge_svc.documents
                        SET title = %s, content = %s, updated_at = NOW()
                        WHERE id = %s
                        """,
                        (title, content, document_id),
                    )
                    # Replace rather than reconcile: chunk boundaries move when content
                    # changes, so matching old positions to new ones has no meaning.
                    connection.execute(
                        "DELETE FROM knowledge_svc.chunks WHERE document_id = %s", (document_id,)
                    )
                    _insert_chunks(connection, document_id, chunks, vectors, hashes)
        except Error as error:
            raise KnowledgeStoreUnavailable(str(error)) from error

        return (
            Document(
                id=document_id,
                source_type=source_type,
                source_ref=source_ref,
                title=title,
                content=content,
                chunks=[Chunk(content=chunk, vector=vector) for chunk, vector in zip(chunks, vectors)],
            ),
            False,
        )

    def delete_by_source(self, source_type: SourceType, source_ref: str) -> bool:
        """Remove this source's document, chunks included. True if there was one."""
        try:
            with self._get_pool().connection() as connection:
                deleted = connection.execute(
                    """
                    DELETE FROM knowledge_svc.documents
                    WHERE source_type = %s AND source_ref = %s
                    RETURNING id
                    """,
                    (source_type, source_ref),
                ).fetchone()
        except Error as error:
            raise KnowledgeStoreUnavailable(str(error)) from error
        return deleted is not None

    def _stored_chunks(self, document_id: str) -> list[Chunk]:
        """The chunk texts of a document. Vectors are left out: they are internal."""
        try:
            with self._get_pool().connection() as connection:
                rows = connection.execute(
                    """
                    SELECT content FROM knowledge_svc.chunks
                    WHERE document_id = %s ORDER BY position
                    """,
                    (document_id,),
                ).fetchall()
        except Error as error:
            raise KnowledgeStoreUnavailable(str(error)) from error
        return [Chunk(content=row["content"]) for row in rows]

    def get_document(self, document_id: UUID, roles: list[str]) -> dict | None:
        """Return a document only when it is visible to one of the caller's roles."""
        try:
            with self._get_pool().connection() as connection:
                return connection.execute(
                    """
                    SELECT d.id::text AS id, d.source_type, d.source_ref, d.title, d.content
                    FROM knowledge_svc.documents d
                    WHERE d.id = %s AND d.allowed_roles && %s::text[]
                    """,
                    (document_id, roles),
                ).fetchone()
        except Error as error:
            raise KnowledgeStoreUnavailable(str(error)) from error

    def search(
        self,
        query: str,
        roles: list[str],
        limit: int = SEARCH_LIMIT,
        *,
        offset: int = 0,
        ranking: Ranking = SEARCH_RANKING,
        exclude_source_ref: str | None = None,
    ) -> tuple[list[dict], bool]:
        """Return the matching rows and whether matching by meaning ran (False: words only)."""
        try:
            vector = _vector_literal(embed_query(query))
        except EmbeddingUnavailable as error:
            # A NULL vector scores 0, so ranking falls back to keyword rank alone.
            logger.warning("Embedding unavailable, searching by keyword only: %s", error)
            vector = None
        params = {
            "q": query,
            "roles": roles,
            "vector": vector,
            "marks": MARK_START + MARK_END,
            "options": HEADLINE_OPTIONS,
            "keyword_weight": ranking.keyword_weight,
            "vector_weight": ranking.vector_weight,
            "model": EMBEDDING_MODEL,
            "min_vector_score": MIN_VECTOR_SCORE,
            "min_keyword_score": ranking.min_keyword_score,
            # Without a vector nothing can pass the meaning test, so fall back to words.
            "meaning_required": ranking.meaning_required and vector is not None,
            "exclude_source_ref": exclude_source_ref,
            "limit": limit,
            "offset": offset,
        }
        try:
            with self._get_pool().connection() as connection:
                return connection.execute(_SEARCH_SQL, params).fetchall(), vector is not None
        except Error as error:
            raise KnowledgeStoreUnavailable(str(error)) from error

    def index_version(self) -> str:
        """A short fingerprint of the indexed documents and chunks; any change to them changes it."""
        try:
            with self._get_pool().connection() as connection:
                row = connection.execute(_INDEX_VERSION_SQL).fetchone()
        except Error as error:
            raise KnowledgeStoreUnavailable(str(error)) from error
        return f"{row['documents']}:{row['documents_digest']}:{row['chunks']}:{row['chunks_digest']}"

    def reindex_missing(self) -> int:
        """Chunk and embed every document with no chunks from the current model; returns how many."""
        try:
            with self._get_pool().connection() as connection:
                documents = connection.execute(
                    """
                    SELECT d.id, d.title, d.content FROM knowledge_svc.documents d
                    WHERE NOT EXISTS (SELECT 1 FROM knowledge_svc.chunks c
                                      WHERE c.document_id = d.id AND c.embedding_model = %s)
                    ORDER BY d.created_at, d.id
                    """,
                    (EMBEDDING_MODEL,),
                ).fetchall()
        except Error as error:
            raise KnowledgeStoreUnavailable(str(error)) from error
        chunked = [(document, split_into_chunks(document["content"])) for document in documents]
        chunked = [(document, chunks) for document, chunks in chunked if chunks]
        if not chunked:
            return 0
        # One provider call for every new chunk; it fails before anything is written.
        vectors, hashes = self._embed_reusing(
            [_embedding_input(document["title"], chunk) for document, chunks in chunked for chunk in chunks]
        )
        try:
            # One transaction: a failure leaves every document unindexed, ready for a rerun.
            with self._get_pool().connection() as connection:
                start = 0
                for document, chunks in chunked:
                    end = start + len(chunks)
                    # Chunks from an older model are replaced, never mixed with the new ones.
                    connection.execute("DELETE FROM knowledge_svc.chunks WHERE document_id = %s", (document["id"],))
                    _insert_chunks(connection, str(document["id"]), chunks, vectors[start:end], hashes[start:end])
                    start = end
        except Error as error:
            raise KnowledgeStoreUnavailable(str(error)) from error
        return len(chunked)


repository = KnowledgeRepository()
