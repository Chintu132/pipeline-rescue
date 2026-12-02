BEGIN;

-- Serialize runs of this schema script in the same database.
SELECT pg_advisory_xact_lock(855370104519001);

CREATE TABLE IF NOT EXISTS incidents (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id uuid NOT NULL,
    dag_id text NOT NULL CHECK (dag_id <> ''),
    run_id text NOT NULL CHECK (run_id <> ''),
    diagnosis jsonb CHECK (jsonb_typeof(diagnosis) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (session_id, id, dag_id, run_id)
);

CREATE TABLE IF NOT EXISTS action_proposals (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id uuid NOT NULL,
    incident_id uuid NOT NULL,
    dag_id text NOT NULL,
    run_id text NOT NULL,
    task_id text NOT NULL CHECK (task_id <> ''),
    map_index integer NOT NULL DEFAULT -1 CHECK (map_index >= -1),
    action text NOT NULL CHECK (action = 'clear_retry'),
    expected_state jsonb NOT NULL CHECK (jsonb_typeof(expected_state) = 'object'),
    status text NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'rejected', 'stale')),
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (session_id, incident_id, dag_id, run_id)
        REFERENCES incidents (session_id, id, dag_id, run_id),
    UNIQUE (session_id, incident_id, dag_id, run_id, id)
);

CREATE TABLE IF NOT EXISTS action_events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id uuid NOT NULL,
    incident_id uuid NOT NULL,
    dag_id text NOT NULL,
    run_id text NOT NULL,
    proposal_id uuid NOT NULL,
    event_type text NOT NULL CHECK (event_type IN (
        'approved', 'rejected', 'claimed', 'submitted', 'succeeded', 'failed', 'unknown'
    )),
    idempotency_key text CHECK (idempotency_key <> ''),
    details jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(details) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (session_id, incident_id, dag_id, run_id, proposal_id)
        REFERENCES action_proposals (session_id, incident_id, dag_id, run_id, id),
    UNIQUE (session_id, idempotency_key),
    CHECK (event_type <> 'claimed' OR idempotency_key IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS agent_steps (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id uuid NOT NULL,
    incident_id uuid NOT NULL,
    dag_id text NOT NULL,
    run_id text NOT NULL,
    step_number integer NOT NULL CHECK (step_number > 0),
    kind text NOT NULL CHECK (kind IN ('tool', 'model')),
    tool_name text CHECK (tool_name <> ''),
    sanitized_inputs jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(sanitized_inputs) = 'object'),
    elapsed_ms integer NOT NULL CHECK (elapsed_ms >= 0),
    status text NOT NULL CHECK (status IN ('succeeded', 'failed', 'timeout')),
    provider text CHECK (provider <> ''),
    model text CHECK (model <> ''),
    input_tokens integer CHECK (input_tokens >= 0),
    output_tokens integer CHECK (output_tokens >= 0),
    estimated_cost_usd numeric(16, 8) CHECK (estimated_cost_usd >= 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (session_id, incident_id, dag_id, run_id)
        REFERENCES incidents (session_id, id, dag_id, run_id),
    UNIQUE (session_id, incident_id, step_number),
    CHECK (
        (kind = 'tool' AND tool_name IS NOT NULL AND provider IS NULL AND model IS NULL
         AND input_tokens IS NULL AND output_tokens IS NULL AND estimated_cost_usd IS NULL)
        OR (kind = 'model' AND tool_name IS NULL AND provider IS NOT NULL AND model IS NOT NULL)
    )
);

COMMIT;
