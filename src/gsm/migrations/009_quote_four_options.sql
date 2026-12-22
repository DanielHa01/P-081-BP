-- REST 1.10.0: a quote may offer up to four options (4-, 5-, 7-seat cars and motorbike).
-- 001 added an unnamed CHECK (rank BETWEEN 1 AND 3 AND fare_vnd >= 0 AND eta_s >= 0); find it by definition.
DO $$
DECLARE
    existing record;
BEGIN
    FOR existing IN
        SELECT conname FROM pg_constraint
        WHERE conrelid = 'quote_options'::regclass AND contype = 'c' AND pg_get_constraintdef(oid) LIKE '%rank%'
    LOOP
        EXECUTE format('ALTER TABLE quote_options DROP CONSTRAINT %I', existing.conname);
    END LOOP;
END $$;

ALTER TABLE quote_options
    ADD CONSTRAINT quote_options_rank_fare_eta CHECK (rank BETWEEN 1 AND 4 AND fare_vnd >= 0 AND eta_s >= 0);
