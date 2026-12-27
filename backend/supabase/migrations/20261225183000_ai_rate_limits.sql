-- Protection anti-abus IA Pro : fenêtres glissantes par utilisateur.
-- Aucun quota journalier ni mécanisme de paiement.

CREATE SCHEMA IF NOT EXISTS private;

REVOKE ALL ON SCHEMA private FROM PUBLIC, anon, authenticated;

CREATE TABLE IF NOT EXISTS private.ai_rate_limit_config (
    operation TEXT PRIMARY KEY,
    requests_per_window INTEGER NOT NULL CHECK (requests_per_window > 0),
    window_seconds INTEGER NOT NULL CHECK (window_seconds > 0)
);

INSERT INTO private.ai_rate_limit_config
    (operation, requests_per_window, window_seconds)
VALUES
    ('vision', 3, 60),
    ('image_generation', 3, 60)
ON CONFLICT (operation) DO UPDATE
SET requests_per_window = EXCLUDED.requests_per_window,
    window_seconds = EXCLUDED.window_seconds;


CREATE TABLE IF NOT EXISTS private.ai_rate_limit_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id UUID NOT NULL,
    operation TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX IF NOT EXISTS idx_ai_rate_events_user_operation_time
ON private.ai_rate_limit_events (user_id, operation, occurred_at);

ALTER TABLE private.ai_rate_limit_config ENABLE ROW LEVEL SECURITY;
ALTER TABLE private.ai_rate_limit_events ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE private.ai_rate_limit_config
FROM PUBLIC, anon, authenticated;

REVOKE ALL ON TABLE private.ai_rate_limit_events
FROM PUBLIC, anon, authenticated;

CREATE OR REPLACE FUNCTION public.reserve_ai_request(p_operation TEXT)
RETURNS TABLE (
    allowed BOOLEAN,
    retry_after_seconds INTEGER,
    limit_value INTEGER,
    window_seconds INTEGER
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog
AS $$
DECLARE
    v_user_id UUID;
    v_limit INTEGER;
    v_window INTEGER;
    v_now TIMESTAMPTZ;
    v_cutoff TIMESTAMPTZ;
    v_count BIGINT;
    v_oldest TIMESTAMPTZ;
    v_retry INTEGER;
BEGIN
    v_user_id := auth.uid();

    IF v_user_id IS NULL THEN
        RAISE EXCEPTION 'Authentification requise'
            USING ERRCODE = '42501';
    END IF;

    -- Le chat est illimité : aucune réservation ni limite par minute.
    IF p_operation = 'chat' THEN
        RETURN QUERY SELECT TRUE, 0, 0, 60;
        RETURN;
    END IF;

    SELECT c.requests_per_window, c.window_seconds
    INTO v_limit, v_window
    FROM private.ai_rate_limit_config AS c
    WHERE c.operation = p_operation;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Opération non autorisée'
            USING ERRCODE = '22023';
    END IF;

    -- Sérialise les réservations concurrentes du même compte
    -- et de la même fonctionnalité.
    PERFORM pg_catalog.pg_advisory_xact_lock(
        pg_catalog.hashtextextended(
            v_user_id::TEXT || ':' || p_operation,
            0
        )
    );

    v_now := clock_timestamp();
    v_cutoff := v_now - pg_catalog.make_interval(secs => v_window);

    DELETE FROM private.ai_rate_limit_events AS e
    WHERE e.user_id = v_user_id
      AND e.operation = p_operation
      AND e.occurred_at <= v_cutoff;

    SELECT COUNT(*), MIN(e.occurred_at)
    INTO v_count, v_oldest
    FROM private.ai_rate_limit_events AS e
    WHERE e.user_id = v_user_id
      AND e.operation = p_operation
      AND e.occurred_at > v_cutoff;

    IF v_count >= v_limit THEN
        v_retry := GREATEST(
            1,
            CEIL(
                EXTRACT(
                    EPOCH FROM (
                        v_oldest
                        + pg_catalog.make_interval(secs => v_window)
                        - v_now
                    )
                )
            )::INTEGER
        );

        RETURN QUERY SELECT FALSE, v_retry, v_limit, v_window;
        RETURN;
    END IF;

    INSERT INTO private.ai_rate_limit_events
        (user_id, operation, occurred_at)
    VALUES
        (v_user_id, p_operation, v_now);

    RETURN QUERY SELECT TRUE, 0, v_limit, v_window;
END;
$$;

REVOKE ALL ON FUNCTION public.reserve_ai_request(TEXT)
FROM PUBLIC, anon, authenticated;

GRANT EXECUTE ON FUNCTION public.reserve_ai_request(TEXT)
TO authenticated;
