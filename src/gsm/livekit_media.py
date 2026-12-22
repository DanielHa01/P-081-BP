"""Small synchronous LiveKit server API port; no agent/provider dependencies."""

import json
from base64 import b64encode
from datetime import timedelta
from typing import Protocol
from urllib.parse import urlsplit

import httpx
import jwt

from src.config import get_settings
from src.gsm.auth import now, unavailable

TOKEN_SECONDS = 60


def configured():
    """Validate trusted browser and internal SFU URLs before signing or making requests."""
    config = get_settings()
    if not config.livekit_production_enabled and config.app_env not in {'development', 'test'}:
        raise unavailable()
    local_hosts = {'localhost', '127.0.0.1', '::1', 'livekit'}
    origins = {value.strip() for value in config.gsm_web_session_origins.split(',')}
    for browser, url, schemes in (
        (True, config.gsm_livekit_url, {'wss', 'ws'}),
        (False, config.gsm_livekit_api_url, {'https', 'http'}),
    ):
        try:
            parsed = urlsplit(url)
            port = parsed.port
        except ValueError:
            raise unavailable() from None
        if (not parsed.hostname or parsed.username is not None or parsed.password is not None
                or parsed.query or parsed.fragment or parsed.path not in ('', '/') or parsed.scheme not in schemes):
            raise unavailable()
        if browser and config.livekit_production_enabled:
            if parsed.scheme != 'wss' or port is not None or f'https://{parsed.netloc}' not in origins:
                raise unavailable()
        elif parsed.hostname not in local_hosts:
            if not (browser and config.app_env == 'test' and config.gsm_livekit_pipeline_qa
                    and parsed.scheme == 'wss' and port is None and f'https://{parsed.netloc}' in origins):
                raise unavailable()
    if (not config.gsm_livekit_api_key or len(config.gsm_livekit_api_secret.get_secret_value()) < 32
            or not config.gsm_livekit_agent_name):
        raise unavailable()
    return config


def signed_token(grants, *, identity=None, metadata=None):
    """Sign only backend-selected grants, with a bounded initial join lifetime."""
    config = configured()
    issued = now().replace(microsecond=0)
    expiry = issued + timedelta(seconds=TOKEN_SECONDS)
    claims = {'iss': config.gsm_livekit_api_key, 'nbf': issued, 'exp': expiry, 'video': grants}
    if identity:
        claims['sub'] = identity
    if metadata:
        claims['metadata'] = json.dumps(metadata, separators=(',', ':'))
    return jwt.encode(claims, config.gsm_livekit_api_secret.get_secret_value(), algorithm='HS256'), expiry


class MediaPort(Protocol):
    """Injected seam for remote dispatch and eventual room removal."""

    def dispatch(self, owner: dict) -> str: ...
    def interrupt(self, owner: dict, response_id, epoch: int) -> None: ...
    def cleanup(self, room: str) -> None: ...


class LiveKitMedia:
    """Explicit dispatch through Twirp JSON; all network calls have a time limit."""

    def _call(self, service, method, body, grants, *, missing_ok=False):
        token, _ = signed_token(grants)
        with httpx.Client(timeout=5, follow_redirects=False, trust_env=False) as client:
            result = client.post(f'{configured().gsm_livekit_api_url.rstrip("/")}/twirp/livekit.{service}/{method}',
                                 json=body, headers={'Authorization': 'Bearer ' + token})
        if missing_ok and result.status_code == 404:
            return {}
        result.raise_for_status()
        return result.json()

    def dispatch(self, owner):
        from src.gsm.livekit_sessions import consent_enabled

        metadata = {'contract_version': 'livekit-session-0.1', 'call_session_id': str(owner['call_id']),
                    'session_id': str(owner['owner_id']), 'generation': owner['generation'],
                    'participant_identity': participant_identity(owner), 'consent_enabled': consent_enabled(),
                    'agent_name': owner['agent_name']}
        if owner.get('caption_enabled'):
            metadata['caption_enabled'] = True
        data = self._call('AgentDispatchService', 'CreateDispatch',
                          {'room': owner['room_name'], 'agent_name': owner['agent_name'],
                           'metadata': json.dumps(metadata, separators=(',', ':'))},
                          {'roomAdmin': True, 'room': owner['room_name']})
        dispatch_id = data.get('id')
        if not isinstance(dispatch_id, str) or not dispatch_id:
            raise ValueError('Missing dispatch identity')
        return dispatch_id

    def interrupt(self, owner, response_id, epoch):
        packet = json.dumps({'type': 'client.interrupt', 'session_id': str(owner['owner_id']),
                             'response_id': str(response_id), 'audio_epoch': epoch}).encode()
        self._call('RoomService', 'SendData', {
            'room': owner['room_name'], 'data': b64encode(packet).decode(),
            'kind': 'RELIABLE', 'topic': 'gsm08.control',
            'destination_identities': ['qa-agent-' + owner['dispatch_id']],
        }, {'roomAdmin': True, 'room': owner['room_name']})

    def cleanup(self, room):
        if not self._room_exists(room):
            return
        grants = {'roomAdmin': True, 'room': room}
        try:
            dispatches = self._call('AgentDispatchService', 'ListDispatch', {'room': room}, grants, missing_ok=True)
            for dispatch in dispatches.get('agent_dispatches', dispatches.get('agentDispatches', [])):
                self._call('AgentDispatchService', 'DeleteDispatch', {'room': room, 'dispatch_id': dispatch['id']},
                           grants, missing_ok=True)
            self._call('RoomService', 'DeleteRoom', {'room': room}, {'roomCreate': True}, missing_ok=True)
        except httpx.HTTPStatusError:
            # A room can disappear between ListRooms and ListDispatch (the SFU can return 503 here).
            if self._room_exists(room):
                raise

    def _room_exists(self, room):
        data = self._call('RoomService', 'ListRooms', {'names': [room]}, {'roomList': True})
        return any(item['name'] == room for item in data.get('rooms', []))


def participant_identity(owner):
    """Opaque per-generation identity contains no customer identifiers."""
    return 'customer-' + str(owner['owner_id'])
