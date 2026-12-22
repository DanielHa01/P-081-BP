from uuid import uuid4

import pytest

from src.services.livekit_worker.authority import Authority, InvalidScopeError, Scope


def test_new_snapshot_cannot_revive_expired_authority():
    call, session = uuid4(), uuid4()
    scope = Scope("livekit-session-0.1", str(call), str(session), 1, f"customer-{session}",
                  False, f"gsm-{session.hex}", "dispatch", "qa")
    data = dict(vars(scope), agent_identity=scope.agent_identity,
                transport="LIVEKIT", controller="AGENT", context_revision=1,
                audio_epoch=2, interrupt_requested=False, interrupt_applied=False)
    authority = Authority(scope)
    authority.observe(data, scope.participant_identity, 0.0, .01)
    assert authority.allowed(.499)
    with pytest.raises(InvalidScopeError):
        authority.observe(data, scope.participant_identity, .4, .501)
    assert not authority.allowed(.501)
