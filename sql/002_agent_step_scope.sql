BEGIN;

SELECT pg_advisory_xact_lock(855370104519001);

-- Older rows have no recorded origin. Keep them readable with a null value.
ALTER TABLE agent_steps
    ADD COLUMN IF NOT EXISTS origin text,
    DROP CONSTRAINT IF EXISTS agent_steps_status_check,
    DROP CONSTRAINT IF EXISTS agent_steps_origin_check;

ALTER TABLE agent_steps
    ADD CONSTRAINT agent_steps_origin_check CHECK (origin IN ('harness', 'model')),
    ADD CONSTRAINT agent_steps_status_check CHECK (
        status IN ('succeeded', 'failed', 'timeout')
        OR (status = 'blocked' AND kind = 'tool' AND origin IS NOT DISTINCT FROM 'model')
    );

COMMIT;
