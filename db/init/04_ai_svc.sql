-- SCRUM-22: one row per AI analysis run.
-- No foreign key to case_svc: the AI service checks the case through GET /cases/{id}.
CREATE SCHEMA IF NOT EXISTS ai_svc;

CREATE TABLE IF NOT EXISTS ai_svc.analyses (
    id UUID PRIMARY KEY,
    case_id UUID NOT NULL,
    requested_by VARCHAR(255) NOT NULL,
    causes JSONB NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(causes) = 'array'),
    recommendations JSONB NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(recommendations) = 'array'),
    sources JSONB NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(sources) = 'array'),
    source_model VARCHAR(128) NOT NULL,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_analyses_case_id_generated_at
    ON ai_svc.analyses (case_id, generated_at DESC);

-- SCRUM-23: a saved row is a completed, successful run, linked to its case and
-- requester, timed by the database, and never edited afterwards.
-- Safe to reapply to a database that already has the SCRUM-22 table.

-- A successful run always has causes and recommendations, so there is no empty default.
ALTER TABLE ai_svc.analyses ALTER COLUMN causes DROP DEFAULT;
ALTER TABLE ai_svc.analyses ALTER COLUMN recommendations DROP DEFAULT;

-- causes: ["possible cause", ...], at least one.
ALTER TABLE ai_svc.analyses
    DROP CONSTRAINT IF EXISTS analyses_causes_complete,
    ADD CONSTRAINT analyses_causes_complete CHECK (
        jsonb_array_length(causes) > 0
        AND NOT jsonb_path_exists(causes, '$[*] ? (@.type() != "string")')
    );

-- recommendations: [{"step": 1, "text": "..."}, ...], at least one.
ALTER TABLE ai_svc.analyses
    DROP CONSTRAINT IF EXISTS analyses_recommendations_complete,
    ADD CONSTRAINT analyses_recommendations_complete CHECK (
        jsonb_array_length(recommendations) > 0
        AND NOT jsonb_path_exists(
            recommendations,
            '$[*] ? (@.type() != "object" || !exists(@.step) || !exists(@.text))'
        )
    );

-- The requester is the Keycloak user id (sub); the model name records what produced the run.
ALTER TABLE ai_svc.analyses
    DROP CONSTRAINT IF EXISTS analyses_requested_by_present,
    ADD CONSTRAINT analyses_requested_by_present CHECK (btrim(requested_by) <> '');

ALTER TABLE ai_svc.analyses
    DROP CONSTRAINT IF EXISTS analyses_source_model_present,
    ADD CONSTRAINT analyses_source_model_present CHECK (btrim(source_model) <> '');

-- The server sets the time: any generated_at sent with the INSERT is replaced.
CREATE OR REPLACE FUNCTION ai_svc.set_analysis_generated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.generated_at := NOW();
    RETURN NEW;
END;
$$;

CREATE OR REPLACE TRIGGER trg_analyses_set_generated_at
    BEFORE INSERT ON ai_svc.analyses
    FOR EACH ROW EXECUTE FUNCTION ai_svc.set_analysis_generated_at();

-- Saved runs are history: a new run is a new row. DELETE stays allowed for case.deleted cleanup.
CREATE OR REPLACE FUNCTION ai_svc.reject_analysis_update()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'ai_svc.analyses rows cannot be updated; save a new analysis instead'
        USING ERRCODE = 'restrict_violation';
END;
$$;

CREATE OR REPLACE TRIGGER trg_analyses_reject_update
    BEFORE UPDATE ON ai_svc.analyses
    FOR EACH ROW EXECUTE FUNCTION ai_svc.reject_analysis_update();
