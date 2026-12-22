"""Rebuild one synthetic voice session from QA semantic telemetry.

Reads either the local ``semantic.jsonl`` / ``worker-semantic.jsonl`` or a ``gcloud logging read --format=json``
export (entries with ``jsonPayload``). Output is per turn: what the customer said, STT, each LLM attempt, each
graph node's input/update/state diff, tool calls, the routing reason, what the agent said, playback/consent
evidence and the booking transition. Nothing is inferred: a missing item is reported as ``missing``.

    python scripts/qa_reconstruct_session.py semantic.jsonl [worker-semantic.jsonl ...] [--call CALL_ID] [--json]
"""

import argparse
import json
import sys
from collections import defaultdict
from heapq import merge
from pathlib import Path


def load(paths) -> list[dict]:
    records = []
    for path in paths:
        text = Path(path).read_text(encoding='utf-8').strip()
        if text.startswith('['):                                   # gcloud logging read --format=json
            records += [entry.get('jsonPayload', entry) for entry in json.loads(text)]
        else:
            records += [json.loads(line) for line in text.split('\n') if line.strip()]   # not splitlines(): U+2028
    return records


def _joined(parts):
    parts = sorted(parts, key=lambda row: row['payload'].get('part', 1))
    text = ''.join(row['payload'].get('raw', row['payload'].get('content', '')) for row in parts)
    cut = any(row.get('cut') or row.get('truncated') for row in parts)
    expected = parts[0]['payload'].get('parts', 1) if parts else 0
    numbers = [row['payload'].get('part', 1) for row in parts]
    declared = {row['payload'].get('parts', 1) for row in parts}
    complete = len(declared) == 1 and numbers == list(range(1, expected + 1))   # one agreed total, exactly 1..n
    state = 'parts_missing' if not complete else 'complete'
    return text, ('truncated+' + state if cut and not complete else 'truncated' if cut else state)


def _attempts(rows):
    by_attempt = defaultdict(lambda: {'messages': [], 'response': [], 'call': None, 'parse': []})
    for row in rows:
        payload = row['payload']
        key = payload.get('attempt_id')
        if row['event'] == 'llm.message':
            by_attempt[key]['messages'].append(row)
        elif row['event'] == 'llm.response':
            by_attempt[key]['response'].append(row)
        elif row['event'] == 'llm.call':
            by_attempt[key]['call'] = payload
        elif row['event'] == 'llm.parse':
            by_attempt[key]['parse'].append(payload)
    result = []
    for key, item in by_attempt.items():
        messages = defaultdict(list)
        for row in item['messages']:
            messages[(row['payload'].get('index'), row['payload'].get('role'))].append(row)
        raw, raw_state = _joined(item['response']) if item['response'] else (None, 'missing')
        result.append({
            'attempt_id': key, 'call': item['call'],
            'messages': [{'role': role, 'content': _joined(rows)[0], 'state': _joined(rows)[1]}
                         for (_, role), rows in sorted(messages.items(), key=lambda kv: kv[0][0] or 0)],
            'raw_response': raw, 'raw_state': raw_state, 'parse': item['parse'],
        })
    return result


def _ordered(rows):
    by_producer = defaultdict(list)
    for row in rows:
        by_producer[row.get('producer_instance', row.get('producer', ''))].append(row)

    def stream(producer, records):
        effective_time = 0
        for row in sorted(records, key=lambda r: r.get('seq', 0)):
            effective_time = max(effective_time, row.get('time_ms', 0))
            yield (effective_time, producer, row.get('seq', 0)), row

    return [row for _, row in merge(*(stream(p, items) for p, items in by_producer.items()), key=lambda entry: entry[0])]


def _session_matches(row, session_id):
    return session_id in (row.get('call_id'), row.get('session_ref'), row.get('rtc_session_id'),
                          row['payload'].get('rtc_session_id'))


def reconstruct(records, call_id=None, *, session_id=None) -> dict:
    records = [r for r in records if 'payload' in r and 'event' in r]
    selector = session_id or call_id
    matched = [r for r in records if selector is None or _session_matches(r, selector)]
    call_ids = {r['call_id'] for r in matched if r.get('call_id')}
    if len(call_ids) > 1:
        raise ValueError('Multiple calls in evidence, provide --session or --call')
    call_id = next(iter(call_ids), None)
    mine = _ordered(r for r in records if call_id is not None and r.get('call_id') == call_id)
    links = {r['payload'].get('generation'): r for r in mine if r['event'] == 'turn.link'}
    worker = [r for r in mine if r.get('producer') == 'worker']
    turns, order = defaultdict(list), []
    by_response = {r['response_id']: r['turn_id'] for r in mine if r.get('response_id') and r.get('turn_id')}
    session_events = []
    for row in mine:
        if row.get('producer') == 'worker':
            continue
        turn = row.get('turn_id') or by_response.get(row.get('response_id'))
        if turn is None:
            session_events.append(row)
            continue
        if turn not in order:
            order.append(turn)
        turns[turn].append(row)
    result = []
    attached_worker = set()
    for turn in order:
        rows = turns[turn]
        by_event = defaultdict(list)
        for row in rows:
            by_event[row['event']].append(row)
        said = [r['payload'].get('transcript') for r in by_event['stt.final'] + by_event['voice.stt_detail'] + by_event['voice.text_detail']]
        generation = next((r['payload'].get('generation') for r in by_event['turn.link']), None)
        link = next((r['payload'] for r in by_event['turn.link']), {})
        joined = [w for w in worker if w.get('turn_id') == turn or
                  by_response.get(w.get('response_id') or w['payload'].get('response_id')) == turn or
                  (generation is not None and w.get('rtc_session_id') == link.get('rtc_session_id')
                   and (w.get('generation') or w['payload'].get('generation')) == generation)]
        attached_worker.update(id(w) for w in joined)
        nodes = []
        inputs = by_event['graph.node.input']
        for done in by_event['graph.node']:
            data = next((r for r in reversed(inputs) if r['payload'].get('node') == done['payload'].get('node')
                         and r.get('seq', 0) < done.get('seq', 0)), None)
            nodes.append({'node': done['payload'].get('node'), 'outcome': done['payload'].get('outcome'),
                          'input': data['payload'].get('input', 'missing') if data else 'missing', 'update': done['payload'].get('update'),
                          'state_after': done['payload'].get('after'), 'state_diff': done['payload'].get('diff'), 'trace_id': done.get('trace_id'),
                          'truncated': done.get('truncated')})
        booking = [r['payload'] for r in by_event['booking.transition']]
        said_back = [r['payload'].get('text') for r in by_event['reply.sent'] + by_event['voice.rtc_reply_detail']]
        acks = [r['payload'] for r in rows if r['event'] == 'playback.ack' or
                (r['event'] == 'voice.interaction' and r['payload'].get('stage', '').startswith('voice.playback.'))]
        result.append({
            'turn_id': turn,
            'trace_id': next((r['trace_id'] for r in rows if r.get('trace_id')), None),
            'customer_said': list(dict.fromkeys(s for s in said if s)) or 'missing',
            'stt_events': [{'event': r['event'], 'payload': r['payload']} for r in by_event['stt.final'] + by_event['voice.stt_detail']] or 'missing',
            'worker_events': [{'event': w['event'], 'payload': w['payload']} for w in joined] or 'none_joined',
            'llm': _attempts(rows) or 'missing',
            'nodes': nodes or 'missing',
            'state': [r['payload'] for r in by_event['graph.state_detail']] or 'missing',
            'tool_calls': [r['payload'] for r in by_event['tool.call']] or 'none',
            'why_next': [r['payload'] for r in by_event['graph.decision_detail'] + by_event['graph.slot_detail']
                         + by_event['graph.decision'] + by_event['graph.candidate_list.offered']
                         + by_event['graph.candidate_list.accepted']] or 'missing',
            'address': [{'event': r['event'], 'payload': r['payload']} for r in rows if r['event'].startswith('graph.address') or r['event'].startswith('graph.candidate_list') or r['event'].startswith('vietmap.')] or 'none',
            'agent_said': list(dict.fromkeys(t for t in said_back if t)) or 'missing',
            'playback': acks or 'missing',
            'booking': booking or 'none',
            'errors': [r['payload'] for r in by_event['voice.error']] or 'none',
            'client': [r['payload'] for r in rows if r['event'] == 'client.diag'] or 'none',
            'timeline': _ordered([*rows, *joined]),
        })
    session_events.extend(w for w in worker if id(w) not in attached_worker)
    return {'call_id': call_id, 'turns': result, 'turn_links': len(links),
            'session_events': _ordered(session_events)}


def render(report: dict) -> str:
    out = [f"# Session {report['call_id']}"]
    for index, turn in enumerate(report['turns'], 1):
        out += [f"\n## Turn {index} · trace {turn['trace_id']}", f"- **Customer said:** {turn['customer_said']}"]
        for attempt in turn['llm'] if isinstance(turn['llm'], list) else []:
            call = attempt['call'] or {}
            out.append(f"- **LLM** {call.get('provider')}/{call.get('operation')} status={call.get('status_code')} "
                       f"tokens={call.get('input_tokens')}/{call.get('output_tokens')} {call.get('latency_ms')}ms "
                       f"raw={attempt['raw_response']!r} parsed={[p.get('parsed', p.get('error_class')) for p in attempt['parse']]}")
        for node in turn['nodes'] if isinstance(turn['nodes'], list) else []:
            out.append(f"- **Node {node['node']}** {node['outcome']} update={node['update']} diff_keys={list((node['state_diff'] or {}).keys())}")
        for tool in turn['tool_calls'] if isinstance(turn['tool_calls'], list) else []:
            out.append(f"- **Tool** {tool.get('name')}({tool.get('arguments')}) -> {tool.get('result')}")
        out.append(f"- **Why next:** {turn['why_next']}")
        out.append(f"- **Agent said:** {turn['agent_said']}")
        out.append(f"- **Playback/consent:** {turn['playback']}")
        out.append(f"- **Booking:** {turn['booking']}")
    return '\n'.join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('files', nargs='+')
    selector = parser.add_mutually_exclusive_group()
    selector.add_argument('--call')
    selector.add_argument('--session', help='Call UUID, HMAC session_ref or LiveKit session UUID')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    report = reconstruct(load(args.files), args.call, session_id=args.session)
    sys.stdout.write((json.dumps(report, ensure_ascii=False, indent=2) if args.json else render(report)) + '\n')


if __name__ == '__main__':
    main()
