CREATE UNIQUE INDEX operator_verbal_consent_handoff_route_revision
    ON operator_verbal_consents (handoff_id, context_revision)
    WHERE purpose = 'ROUTE';
