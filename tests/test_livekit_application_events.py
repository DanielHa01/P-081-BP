import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

from src.services.livekit_worker.application_events import publish


def test_redacted_event_is_scoped_and_bad_playback_claims_are_ignored():
    async def run():
        sender = AsyncMock()
        media = SimpleNamespace(
            allowed=lambda: True,
            authority=SimpleNamespace(fences=(3, 9)),
            scope=SimpleNamespace(participant_identity="customer-owner"),
            ctx=SimpleNamespace(room=SimpleNamespace(local_participant=SimpleNamespace(publish_data=sender))),
        )
        await publish(media, "transcript.final", 9)
        await publish(media, "agent.processing", 8)
        await publish(media, "agent.speaking", 9)
        sender.assert_awaited_once()
        args, kwargs = sender.await_args
        assert json.loads(args[0]) == {
            "type": "transcript.final", "audio_epoch": 9, "speaker": "customer", "text": "[redacted]"
        }
        assert kwargs == {"reliable": True, "topic": "gsm08.events", "destination_identities": ["customer-owner"]}
        media.allowed = lambda: False
        await publish(media, "agent.processing", 9)
        sender.assert_awaited_once()

    asyncio.run(run())


def test_application_event_delivery_failure_does_not_break_media():
    async def run():
        sender = AsyncMock(side_effect=RuntimeError("internal error details"))
        media = SimpleNamespace(
            allowed=lambda: True, authority=SimpleNamespace(fences=(1, 1)),
            scope=SimpleNamespace(participant_identity="customer-owner"),
            ctx=SimpleNamespace(room=SimpleNamespace(local_participant=SimpleNamespace(publish_data=sender))),
        )
        await publish(media, "session.error", 1)
        sender.assert_awaited_once()
        assert "internal error details" not in sender.await_args.args[0].decode()

    asyncio.run(run())


def test_caption_is_sent_only_for_the_granted_session():
    async def run():
        sender = AsyncMock()
        scope = SimpleNamespace(participant_identity="customer-owner", caption_enabled=False)
        media = SimpleNamespace(
            allowed=lambda: True, authority=SimpleNamespace(fences=(1, 1)), scope=scope,
            ctx=SimpleNamespace(room=SimpleNamespace(local_participant=SimpleNamespace(publish_data=sender))),
        )
        await publish(media, "transcript.partial", 1, text="điểm đến")
        await publish(media, "transcript.final", 1, text="điểm đến")
        assert sender.await_count == 1
        assert json.loads(sender.await_args.args[0])["text"] == "[redacted]"
        scope.caption_enabled = True
        await publish(media, "transcript.partial", 1, text="điểm đến")
        assert json.loads(sender.await_args.args[0])["text"] == "điểm đến"

    asyncio.run(run())


def test_state_notice_and_response_completion_are_directed_without_captions():
    async def run():
        sender = AsyncMock()
        media = SimpleNamespace(allowed=lambda: True, authority=SimpleNamespace(fences=(2, 3)),
                                scope=SimpleNamespace(participant_identity="customer-owner", caption_enabled=False),
                                ctx=SimpleNamespace(room=SimpleNamespace(local_participant=SimpleNamespace(publish_data=sender))))
        await publish(media, "server.state.updated", 3, text="private")
        await publish(media, "server.state.updated", 3, response_id="next-response")
        await publish(media, "voice.notice", 3, text="private")
        await publish(media, "voice.notice", 3, ends_reply=False)
        await publish(media, "server.response.finished", 3, response_id="response-id")
        await publish(media, "server.response.finished", 2, response_id="stale-id")
        packets = [json.loads(call.args[0]) for call in sender.await_args_list]
        assert [packet["type"] for packet in packets] == [
            "server.state.updated", "server.state.updated", "voice.notice", "voice.notice", "server.response.finished",
        ]
        assert packets[0] == {"type": "server.state.updated", "audio_epoch": 3}
        assert packets[1] == {"type": "server.state.updated", "audio_epoch": 3, "response_id": "next-response"}
        assert packets[2]["endsInput"] and packets[2]["endsReply"] and "private" not in packets[2]["message"]
        assert packets[3]["endsInput"] and not packets[3]["endsReply"]
        assert packets[4]["response_id"] == "response-id"
        assert all(call.kwargs["destination_identities"] == ["customer-owner"] for call in sender.await_args_list)

    asyncio.run(run())
