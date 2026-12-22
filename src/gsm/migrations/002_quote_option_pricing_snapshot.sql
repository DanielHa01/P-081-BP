-- Freeze pricing metadata from the policy selected by each existing option.
ALTER TABLE quote_options
    ADD COLUMN fare_basis fare_basis,
    ADD COLUMN pricing_policy_version varchar(40);

UPDATE quote_options AS option
SET fare_basis = policy.basis,
    pricing_policy_version = policy.version
FROM pricing_policies AS policy
WHERE policy.id = option.pricing_policy_id;

ALTER TABLE quote_options
    ALTER COLUMN fare_basis SET NOT NULL,
    ALTER COLUMN pricing_policy_version SET NOT NULL;
