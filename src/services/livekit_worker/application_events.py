"""Send existing UI event payloads over directed LiveKit data packets."""

import asyncio
import json
import logging

from .lifecycle import stage

LOG = logging.getLogger(__name__)
_PAYLOAD = {
    "agent.transcribing": {},
    "agent.processing": {},
    "transcript.final": {"speaker": "customer", "text": "[redacted]"},
    "transcript.partial": {},
    "server.response.started": {},
    "server.response.finished": {},
    "server.state.updated": {},
    "ui.request_device_location": {},
    "voice.notice": {"message": "Chưa xử lý được câu nói. Bác có thể nói lại.", "endsInput": True, "endsReply": True},
    "session.error": {"message": "Kết nối trợ lý bị gián đoạn. Bác vui lòng thử lại."},
}


async def publish(media, event_type, epoch, *, text=None, speaker="customer", response_id=None,
                  ends_reply=True, context_revision=None):
    # The UI assigns its existing local envelope and sequence to every event.
    if event_type not in _PAYLOAD or not media.allowed() or media.authority.fences[1] != epoch:
        return
    packet = {"type": event_type, "audio_epoch": epoch, **_PAYLOAD[event_type]}
    captions = getattr(media.scope, "caption_enabled", False)
    if event_type == "transcript.partial":
        if not captions or not text:
            return
        packet["text"] = text[:2000]
    elif event_type == "transcript.final":
        if captions and text:
            packet.update(text=text[:2000], speaker=speaker)
        elif speaker != "customer":
            return
    elif event_type in {"server.response.started", "server.response.finished"}:
        if not response_id:
            return
        packet["response_id"] = response_id
    elif event_type == "server.state.updated" and response_id:
        packet["response_id"] = response_id
    elif event_type == "ui.request_device_location":
        if not response_id or context_revision != media.authority.fences[0]:
            return
        packet.update(session_id=media.scope.session_id, response_id=response_id, context_revision=context_revision)
    elif event_type == "voice.notice" and not ends_reply:
        packet.update(message="Chưa nghe rõ. Bác nói lại giúp em nhé.", endsReply=False)
    try:
        with stage("application_" + event_type.replace(".", "_")):
            async with asyncio.timeout(.1):
                await media.ctx.room.local_participant.publish_data(
                    json.dumps(packet, separators=(",", ":")).encode(),
                    reliable=True, topic="gsm08.events",
                    destination_identities=[media.scope.participant_identity],
                )
    except Exception:
        # A transient UI delivery failure must not cancel a voice or booking turn.
        LOG.warning("LiveKit application event delivery failed: %s", event_type)
