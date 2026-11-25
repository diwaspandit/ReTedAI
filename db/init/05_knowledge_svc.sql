-- Knowledge service storage (SCRUM-33). Safe to reapply to an existing database.
-- Only the Knowledge service reads or writes this schema; other stores are
-- referenced by ID only, never by foreign key.

-- One row per runbook, doc, or past case.
CREATE TABLE IF NOT EXISTS knowledge_svc.documents (
    id            UUID PRIMARY KEY,
    source_type   VARCHAR(20) NOT NULL
        CHECK (source_type IN ('runbook', 'past_case', 'doc')),
    source_ref    VARCHAR(255),          -- e.g. the case UUID for a past case (no FK)
    title         VARCHAR(300) NOT NULL,
    content       TEXT NOT NULL,
    allowed_roles TEXT[] NOT NULL DEFAULT '{analyst,approver,admin}',  -- who may see it in search
    -- Filled in by PostgreSQL. Title words (A) weigh more than content words (B).
    search_tsv    TSVECTOR GENERATED ALWAYS AS (
                      setweight(to_tsvector('english', title), 'A') ||
                      setweight(to_tsvector('english', content), 'B'))
                  STORED,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_documents_search
    ON knowledge_svc.documents USING GIN (search_tsv);

-- A document's source is its identity (SCRUM-78): importing the same resolved case twice
-- must update the one document, never add a second. The service upserts on this pair,
-- and this index is what makes that an impossibility rather than a convention, including
-- when two imports race. Runbooks and docs with no source_ref are not constrained.
--
-- If this fails with a uniqueness violation, the database already holds duplicates from
-- before the upsert existed. That is a decision about which copy to keep, so it is left
-- to a human rather than resolved here by deleting rows.
CREATE UNIQUE INDEX IF NOT EXISTS idx_documents_source_identity
    ON knowledge_svc.documents (source_type, source_ref) WHERE source_ref IS NOT NULL;

-- Smaller pieces of each document; holds the vector half of hybrid search.
CREATE TABLE IF NOT EXISTS knowledge_svc.chunks (
    id          UUID PRIMARY KEY,
    document_id UUID NOT NULL REFERENCES knowledge_svc.documents(id) ON DELETE CASCADE,  -- same schema: FK is fine
    position    INT NOT NULL,
    content     TEXT NOT NULL,
    embedding   vector(1536) NOT NULL,  -- OpenAI text-embedding-3-small (SCRUM-76)
    -- Which model made the vector, and a SHA-256 of the exact (redacted) text it was
    -- made from: search compares only vectors from the current model, and an unchanged
    -- text reuses its stored vector instead of calling the provider again.
    embedding_model VARCHAR(100) NOT NULL,
    content_hash    CHAR(64) NOT NULL
);

-- Upgrade from the 16-dimension placeholder vectors (SCRUM-33). They cannot be
-- converted and must never be compared with real embeddings, so the chunks are
-- dropped; documents are kept and stay searchable by keyword until re-embedded
-- with `docker compose run --rm knowledge python -m app.reindex`.
DO $$
BEGIN
    IF (SELECT atttypmod FROM pg_attribute
        WHERE attrelid = 'knowledge_svc.chunks'::regclass AND attname = 'embedding') <> 1536 THEN
        DELETE FROM knowledge_svc.chunks;
        ALTER TABLE knowledge_svc.chunks ALTER COLUMN embedding TYPE vector(1536);
    END IF;
END $$;

-- Upgrade chunks stored before embedding_model and content_hash existed. The hash is
-- taken over redacted text, which only the service can produce, so these chunks are
-- dropped too and rebuilt by the same reindex command.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                   WHERE table_schema = 'knowledge_svc' AND table_name = 'chunks'
                     AND column_name = 'content_hash') THEN
        DELETE FROM knowledge_svc.chunks;
        ALTER TABLE knowledge_svc.chunks
            ADD COLUMN embedding_model VARCHAR(100) NOT NULL,
            ADD COLUMN content_hash CHAR(64) NOT NULL;
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_chunks_document
    ON knowledge_svc.chunks (document_id);

-- Finds a stored vector for unchanged text.
CREATE INDEX IF NOT EXISTS idx_chunks_reuse
    ON knowledge_svc.chunks (embedding_model, content_hash);
