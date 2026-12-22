-- Leave the legacy/password and Firebase identity columns and user IDs intact.
ALTER TABLE users ADD COLUMN email_otp_address text COLLATE "C",
    ADD COLUMN email_otp_verified_at timestamptz;

ALTER TABLE users DROP CONSTRAINT users_complete_identity;
ALTER TABLE users ADD CONSTRAINT users_complete_identity CHECK (
    ((email IS NULL) = (password_hash IS NULL)) AND
    ((phone_issuer IS NULL) = (phone_subject IS NULL)) AND
    (email IS NOT NULL OR phone_subject IS NOT NULL OR email_otp_address IS NOT NULL)
);
ALTER TABLE users ADD CONSTRAINT users_email_otp_identity UNIQUE (email_otp_address),
    ADD CONSTRAINT users_email_otp_normalized CHECK (
        (email_otp_verified_at IS NULL OR email_otp_address IS NOT NULL) AND
        (email_otp_address IS NULL OR (
            phone_subject IS NULL AND email_otp_address = lower(btrim(email_otp_address)) AND
            length(email_otp_address) BETWEEN 3 AND 254 AND
            length(email_otp_address) = octet_length(email_otp_address)
        ))
    );

-- Legacy rows may collide after normalization. Leave them intact and prevent
-- self-service enrollment for any address claimed by one or more legacy rows.
CREATE INDEX users_legacy_email_normalized ON users (lower(btrim(email COLLATE "C", E' \t\n\r\f\013')))
    WHERE email IS NOT NULL;
