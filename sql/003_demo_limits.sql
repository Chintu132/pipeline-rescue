BEGIN;

SELECT pg_advisory_xact_lock(855370104519001);

CREATE TABLE IF NOT EXISTS demo_session_budget (
    session_id uuid PRIMARY KEY,
    runs integer NOT NULL DEFAULT 0 CHECK (runs >= 0),
    reserved_usd_micros bigint NOT NULL DEFAULT 0 CHECK (reserved_usd_micros >= 0)
);

CREATE TABLE IF NOT EXISTS demo_daily_budget (
    budget_day date PRIMARY KEY,
    model_calls integer NOT NULL DEFAULT 0 CHECK (model_calls >= 0),
    reserved_usd_micros bigint NOT NULL DEFAULT 0 CHECK (reserved_usd_micros >= 0)
);

COMMIT;
