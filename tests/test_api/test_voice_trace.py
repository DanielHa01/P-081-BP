import json
from uuid import uuid4

from scripts.voice_trace import Timeline, parse


def test_trace_reader_filters_unmarked_lines_and_non_metric_fields():
    call_id = str(uuid4())
    event = {
        'stage': 'voice.stt', 'at_unix_ms': 1700000000000, 'call_id': call_id,
        'elapsed_ms': 240.1, 'ok': True, 'transcript': 'private content', 'audio_epoch': 'unexpected text',
    }
    assert parse('INFO: ' + json.dumps(event)) is None
    record = parse('INFO:     GSM_VOICE_TRACE ' + json.dumps(event))
    assert record is not None
    assert record[3] == {'call_id': call_id}
    assert record[4] == {'elapsed_ms': 240.1, 'ok': True}


def test_trace_reader_correlates_only_matching_turn_and_response():
    ids = {key: str(uuid4()) for key in ('call_id', 'turn_id', 'response_id')}
    timeline = Timeline()
    timeline.observe('voice.endpoint.silence', 1000, ids, {})
    timeline.observe('voice.turn.submitted', 1030, ids, {})
    timeline.observe('graph.tool.read_call', 1100, ids, {})
    timeline.observe('graph.tool.search_address', 1200, ids, {})
    tools = {}
    timeline.observe('voice.graph', 1300, ids, tools)
    assert tools == {'tool_calls': 2, 'search_address_calls': 1}
    first = {}
    timeline.observe('voice.first_chunk', 1570, ids, first)
    assert first == {'endpoint_to_first_chunk_ms': 570, 'submitted_to_first_chunk_ms': 540}

    timeline.observe('voice.response.finished', 2400, ids, {})
    wrong = {}
    timeline.observe('voice.playback.ack', 2500, {**ids, 'response_id': str(uuid4())}, wrong)
    assert wrong == {}
    timeline.observe('voice.cancel.interrupt', 2550, ids, {})
    cancelled = {}
    timeline.observe('voice.playback.ack', 2600, ids, cancelled)
    assert cancelled == {}

    ids['response_id'] = str(uuid4())
    timeline.observe('voice.response.finished', 2900, ids, {})
    completed = {}
    timeline.observe('voice.playback.ack', 3000, ids, completed)
    assert completed == {'wire_finished_to_ack_ms': 100}
