CREATE TABLE IF NOT EXISTS case_svc.cases (
    id UUID PRIMARY KEY,
    title VARCHAR(160) NOT NULL,
    description VARCHAR(5000) NOT NULL,
    priority VARCHAR(32) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'open',
    diagnosis TEXT,
    created_by VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS case_svc.case_actions (
    id UUID PRIMARY KEY,
    case_id UUID NOT NULL REFERENCES case_svc.cases(id) ON DELETE CASCADE,
    action VARCHAR(255) NOT NULL,
    actor VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_cases_created_at
    ON case_svc.cases (created_at DESC);

CREATE INDEX IF NOT EXISTS idx_case_actions_case_id
    ON case_svc.case_actions (case_id);
-- Safe to reapply to an existing database when upgrading assignment support.
ALTER TABLE case_svc.cases ADD COLUMN IF NOT EXISTS assigned_to VARCHAR(255);
ALTER TABLE case_svc.cases ADD COLUMN IF NOT EXISTS assigned_at TIMESTAMPTZ;

-- The engineer's confirmed final resolution (SCRUM-78). A case cannot reach the
-- 'resolved' status without a non-blank value here; the Case service enforces that,
-- since the rule depends on the status changing and not on the column alone.
ALTER TABLE case_svc.cases ADD COLUMN IF NOT EXISTS resolution TEXT;

-- One row per pending or finished attempt to mirror a case into the Knowledge service
-- (SCRUM-78). Written in the same transaction as the case it describes, so a resolved
-- case always has its sync recorded; the HTTP call itself happens after that commit.
--
-- There is no message broker: SCRUM-86 removed RabbitMQ, so the resolve request makes
-- the first attempt and `python -m app.sync_pending` retries whatever is left.
CREATE TABLE IF NOT EXISTS case_svc.knowledge_syncs (
    id         UUID PRIMARY KEY,
    -- No FK to knowledge_svc: that schema belongs to another service and is reached
    -- only over HTTP. The case reference is a real FK because it is in this schema.
    case_id    UUID NOT NULL REFERENCES case_svc.cases(id) ON DELETE CASCADE,
    operation  VARCHAR(16) NOT NULL CHECK (operation IN ('publish', 'withdraw')),
    -- SHA-256 of the exact title and resolution this row was created for, so the
    -- sweeper can tell a row that still describes the case from one overtaken by a
    -- later edit. NULL for a withdraw, which carries no content.
    content_hash CHAR(64),
    status     VARCHAR(16) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'synced', 'failed', 'superseded')),
    attempts   INT NOT NULL DEFAULT 0,
    last_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- The sweeper's query: the oldest work still to do.
CREATE INDEX IF NOT EXISTS idx_knowledge_syncs_pending
    ON case_svc.knowledge_syncs (status, created_at);

-- Enqueuing supersedes any earlier pending row for the same case, so one is all there
-- should ever be. This makes that an invariant the database holds rather than a habit
-- of the code, which matters because two stale rows could publish out of order.
CREATE UNIQUE INDEX IF NOT EXISTS idx_knowledge_syncs_one_pending
    ON case_svc.knowledge_syncs (case_id) WHERE status = 'pending';
