-- Existing development identities retain their IDs, roles and bookings.
ALTER TABLE users ALTER COLUMN email DROP NOT NULL, ALTER COLUMN password_hash DROP NOT NULL;
ALTER TABLE users ADD COLUMN phone_issuer text, ADD COLUMN phone_subject text;
ALTER TABLE users ADD CONSTRAINT users_phone_identity UNIQUE (phone_issuer, phone_subject);
ALTER TABLE users ADD CONSTRAINT users_complete_identity CHECK (
    ((email IS NULL) = (password_hash IS NULL)) AND
    ((phone_issuer IS NULL) = (phone_subject IS NULL)) AND
    (email IS NOT NULL OR phone_subject IS NOT NULL)
);

CREATE TABLE phone_otp_challenges (
    id uuid PRIMARY KEY,
    issuer text NOT NULL,
    phone_hash text NOT NULL,
    client_hash text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    expires_at timestamptz NOT NULL,
    attempts smallint NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 5),
    session_info text
);
CREATE INDEX phone_otp_created ON phone_otp_challenges (created_at);
CREATE INDEX phone_otp_phone ON phone_otp_challenges (issuer, phone_hash, created_at);
CREATE INDEX phone_otp_client ON phone_otp_challenges (issuer, client_hash, created_at);
