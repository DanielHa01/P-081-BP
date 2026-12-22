import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import { promisify } from 'node:util';
import { armBrowserOutput, sampleBaselineMedia } from './qa-audio-measure.mjs';

const run = promisify(execFile);

export async function runNativeGraphSmoke({ page, mic, session, api, accessToken, hostClock, probeHostClock }) {
  const bookingCase = process.env.GSM_RTC_NATIVE_BOOKING_CASE;
  assert.ok(!bookingCase || ['valid', 'interrupted', 'replay', 'modify'].includes(bookingCase));
  assert.equal(session.consent_enabled, Boolean(bookingCase));
  const callId = session.call_session_id;
  assert.match(callId, /^[a-f0-9-]{36}$/);
  const tracePath = process.env.GSM_LIVEKIT_VIETNOTE_TRACE;
  const trace = () => readFileSync(tracePath, 'utf8').split('\n').slice(0, -1).map(JSON.parse)
    .filter(({ session_id }) => session_id === session.session_id);
  const apiPath = api + '/api/v1/calls/' + callId;
  const headers = { Authorization: 'Bearer ' + accessToken };
  const ackPath = apiPath + '/livekit/playback-finished';
  const acks = [];
  page.on('response', (response) => {
    if (response.url() === ackPath) acks.push({ status: response.status(), body: response.request().postDataJSON() });
  });
  const feed = (fixture) => {
    const file = fixture === 'route' && process.env.GSM_RTC_BOOKING_ROUTE_WAV
      ? process.env.GSM_RTC_BOOKING_ROUTE_WAV : join(process.env.GSM_RTC_BOOKING_FIXTURES, fixture + '.wav');
    return run('powershell.exe', ['-NoProfile', '-File', process.env.GSM_RTC_NATIVE_MIC_FEEDER, file], { timeout: 20000 });
  };
  const waitFor = async (check, message, timeout = 45000) => {
    const deadline = Date.now() + timeout;
    do {
      const result = await check();
      if (result) return result;
      assert.ok(!trace().some(({ event }) => event === 'sdk_closed'), 'Native session ended before ' + message);
      await sleep(120);
    } while (Date.now() < deadline);
    assert.fail(message);
  };
  const get = async (path) => {
    const response = await fetch(path, { headers });
    assert.equal(response.status, 200);
    return (await response.json()).data;
  };
  await page.locator('audio[data-livekit-qa-audio]').waitFor({ state: 'attached', timeout: 40000 });
  await mic.click();
  await page.getByLabel('Cấu hình thu âm thực tế').waitFor();
  await armBrowserOutput(page, { sampleRtp: false, measureMic: true });
  await page.waitForFunction(() => window.qaOutput?.firstPcmEpochMs, undefined, { timeout: 20000 });
  const media = await sampleBaselineMedia(page);
  const microphone = media.peers.flatMap((p) => p.microphone).find((m) => m.state === 'live');
  console.log(JSON.stringify({ nativeCapture: microphone ?? null }));
  assert.ok(microphone?.settings.echoCancellation && microphone.settings.noiseSuppression && microphone.settings.autoGainControl);

  const turns = [];
  let fixture = bookingCase ? 'route' : 'interrupt';
  if (bookingCase) {
    await waitFor(() => trace().find(({ event }) => event === 'native_greeting_done'), 'Agent greeting did not finish');
  }
  let offer;
  let before;
  let lastState;
  let modified = false;
  const browserEpoch = (workerEpoch) => workerEpoch - hostClock.offsetMs;
  for (let ordinal = 1; ordinal <= 8; ordinal += 1) {
    const clip = fixture === 'interrupt' ? 'motorbike' : fixture;
    if (clip === 'modify') {
      before = { quote: lastState.current_quote_id, pickup: lastState.route.pickup.display_address,
        dropoff: lastState.route.dropoff.display_address, fare: lastState.current_quote_id };
      modified = true;
    }
    const beforeAudio = bookingCase ? await page.evaluate(() => window.qaOutput.agentFrames.length) : null;
    await feed(clip);
    const deadline = Date.now() + 75000;
    let events, result, finished;
    do {
      events = trace();
      assert.ok(!events.some(({ event }) => event === 'sdk_closed'), 'Authority lost during native graph turn');
      result = events.filter(({ event }) => event === 'native_graph_result')[ordinal - 1];
      if (result?.booking_playback && bookingCase === 'modify') {
        assert.fail('A booking offer appeared during the route-modification case');
      }
      if (result?.booking_playback && bookingCase) {
        return await verifyBooking({ bookingCase, page, api, apiPath, result, callId, session, acks, ackPath, headers,
          trace, waitFor, get, feed, microphone });
      }
      finished = result && events.find((e) => e.event === 'native_reply_finished' && e.response_id === result.response_id);
      if (!finished) await sleep(180);
      assert.ok(Date.now() < deadline, 'Native graph reply did not finish');
    } while (!finished);
    assert.equal(finished.interrupted, false);
    await sleep(350);
    const heard = await page.evaluate(({ begin, end, beforeAudio }) => window.qaOutput.agentFrames
      .slice(beforeAudio ?? 0).filter(([time, rms]) => (beforeAudio !== null || (time >= begin && time <= end)) && rms >= .002).length,
    { begin: browserEpoch(result.epoch_ms), end: browserEpoch(finished.epoch_ms) + 300, beforeAudio });
    assert.ok(heard >= 15, 'No audible native reply in Chromium');
    const final = events.filter(({ event }) => event === 'final')[ordinal - 1];
    assert.ok(final?.text);
    console.log(JSON.stringify({ nativeTurn: ordinal, fixture, graphMs: result.graph_ms,
      purpose: result.purpose, transcript: final.text, reply: result.text, audibleFrames: heard }));
    turns.push({ turnId: result.turn_id, responseId: result.response_id, generation: result.generation, fixture, heard });

    const state = (await get(apiPath)).state_snapshot;
    assert.equal(state.current_booking_id, null);
    lastState = state;
    if (bookingCase === 'modify' && state.current_confirmation_request_id) {
      assert.fail('A booking offer is current during the route-modification case');
    }
    if (modified && state.route?.dropoff?.display_address !== before.dropoff
      && /nhà thờ/iu.test(state.route?.dropoff?.display_address ?? '')) {
      return await verifyModify({ before, state, callId, turns, microphone });
    }
    const text = result.text.toLocaleLowerCase('vi');
    if (result.purpose === 'ROUTE') {
      assert.ok(text.includes('nhà hát lớn') && text.includes('hồ hoàn kiếm'),
        'Agent read back a route different from the Vietnamese fixture');
    }
    if (state.current_confirmation_request_id) {
      assert.equal(result.purpose, 'BOOKING');
      assert.equal(result.ack_required, false);
      assert.ok(state.route.confirmed && state.current_quote_id);
      offer = await get(api + '/api/v1/confirmation-requests/' + state.current_confirmation_request_id);
      assert.equal(offer.status, 'PENDING');
      assert.ok(offer.amount_vnd > 0);
      const route = [state.route.pickup.display_address, state.route.dropoff.display_address]
        .map((label) => label.toLocaleLowerCase('vi'));
      assert.ok(route[0].includes('nhà hát lớn') && route[1].includes('hồ hoàn kiếm'));
      break;
    }
    if (result.ack_required) {
      const status = await page.evaluate(async ({ url, bearer, body }) => {
        const response = await fetch(url, { method: 'POST',
          headers: { Authorization: 'Bearer ' + bearer, 'Content-Type': 'application/json' },
          body: JSON.stringify(body) });
        return response.status;
      }, { url: apiPath + '/livekit/native-playback-finished', bearer: accessToken, body: {
        session_id: session.session_id, response_id: result.response_id,
        audio_epoch: result.audio_epoch, context_revision: result.context_revision,
      } });
      assert.equal(status, 200, 'Browser route playback was rejected');
    }

    if (modified) {
      if (text.includes('số 1,')) fixture = 'first';
      else if (text.includes('hai điểm này đúng không')) fixture = 'yes';
      else if (text.includes('vị trí em đề xuất')) fixture = 'choose';
      else assert.fail('Unexpected reply after route modification: ' + text.slice(0, 120));
    } else if (fixture === 'interrupt') fixture = 'route';
    else if (state.route.confirmed && state.current_quote_id) fixture = bookingCase === 'modify' ? 'modify' : 'motorbike';
    else if (text.includes('hai điểm này đúng không')) fixture = 'yes';
    else if (text.includes('vị trí em đề xuất')) fixture = 'choose';
    else if (text.includes('số 1,')) fixture = 'first';
    else {
      assert.ok(ordinal <= 2, 'Unexpected clarification outside the verified fixtures');
      fixture = 'route';
    }
  }
  assert.notEqual(bookingCase, 'modify', 'The modify case ended without reaching the destination oracle');
  assert.ok(offer, 'The conversation did not reach a booking offer');
  const events = trace();
  assert.equal(events.filter(({ event }) => event === 'commit').length, turns.length);
  assert.equal(events.filter(({ event }) => event === 'native_graph_submit').length, turns.length);
  assert.equal(new Set(turns.map(({ turnId }) => turnId)).size, turns.length);
  assert.ok(events.find(({ event }) => event === 'native_greeting_done')?.interrupted,
    'The first utterance did not interrupt the greeting');
  const observation = await page.evaluate(() => {
    const output = window.qaOutput;
    return { micFrames: output.micFrames, agentFrames: output.agentFrames, ...output.clockError() };
  });
  const endHostClock = await probeHostClock(page, callId, accessToken);
  console.log(JSON.stringify({ nativeGraphObservation: observation, hostClock, endHostClock }));
  const scope = "'" + callId + "'";
  const { stdout } = await run('docker', ['exec', 'gsm08-rtc-pg', 'psql', '-U', 'postgres', '-d', 'gsm08_rtc', '-Atc',
    'SELECT (SELECT count(*) FROM bookings WHERE call_session_id=' + scope + '), ' +
    " (SELECT count(*) FROM call_events WHERE event_type='internal.presentation.completed' " +
    " AND payload_redacted->>'purpose'='BOOKING' AND call_session_id=" + scope + '), ' +
    " (SELECT count(*) FROM idempotency_records i JOIN confirmation_requests c ON c.id=i.key " +
    " WHERE i.operation='CREATE_BOOKING' AND c.call_session_id=" + scope + ')'], { timeout: 10000 });
  assert.equal(stdout.trim(), '0|0|0');
  return { nativeGraph: true, turns, bookings: 0, confirmation: offer.status, fareVnd: offer.amount_vnd,
    vehicle: offer.vehicle_category, capture: microphone.settings };
}

async function verifyModify({ before, state, callId, turns, microphone }) {
  assert.match(before.pickup, /nhà hát lớn/iu);
  assert.match(before.dropoff, /hồ hoàn kiếm/iu);
  assert.equal(state.route.pickup.display_address, before.pickup, 'Pickup changed during destination edit');
  assert.match(state.route.dropoff.display_address, /nhà thờ/iu);
  assert.notEqual(state.route.dropoff.display_address, before.dropoff);
  assert.equal(state.route.confirmed, false, 'Route stayed confirmed after the destination change');
  assert.equal(state.current_booking_id, null);
  assert.equal(state.current_confirmation_request_id, null, 'Offer survived the destination change');
  assert.equal(state.current_quote_id, null, 'A quote is still current after the destination change');
  assert.match(before.quote ?? '', /^[a-f0-9-]{36}$/);
  const scope = "'" + callId + "'";
  const { stdout } = await run('docker', ['exec', 'gsm08-rtc-pg', 'psql', '-U', 'postgres', '-d', 'gsm08_rtc', '-Atc', `
    SELECT json_build_object('bookings',(SELECT count(*) FROM bookings WHERE call_session_id=${scope}),
      'commands',(SELECT count(*) FROM idempotency_records i JOIN confirmation_requests c ON c.id=i.key
        WHERE i.operation='CREATE_BOOKING' AND c.call_session_id=${scope}),
      'confirmation_requests',(SELECT count(*) FROM confirmation_requests WHERE call_session_id=${scope}),
      'pending_offers',(SELECT count(*) FROM confirmation_requests WHERE call_session_id=${scope} AND status='PENDING'),
      'old_quote_status',(SELECT status FROM quotes WHERE id='${before.quote}'),
      'old_quote_dropoff',(SELECT dropoff->>'display_address' FROM quotes WHERE id='${before.quote}'),
      'current_quote_status',(SELECT status FROM quotes WHERE id='${state.current_quote_id ?? '00000000-0000-0000-0000-000000000000'}'),
      'current_quote_dropoff',(SELECT dropoff->>'display_address' FROM quotes WHERE id='${state.current_quote_id ?? '00000000-0000-0000-0000-000000000000'}'));
  `], { timeout: 10000 });
  const db = JSON.parse(stdout);
  assert.deepEqual([db.bookings, db.commands, db.pending_offers], [0, 0, 0]);
  assert.equal(db.old_quote_status, 'INVALIDATED', 'Old quote was not invalidated');
  return { bookingCase: 'modify', callId, turns: turns.length, before,
    after: { pickup: state.route.pickup.display_address, dropoff: state.route.dropoff.display_address,
      quote: state.current_quote_id, confirmed: state.route.confirmed, offer: state.current_confirmation_request_id },
    db, capture: microphone.settings };
}

async function verifyBooking({ bookingCase, page, api, apiPath, result, callId, session, acks, ackPath, headers,
  trace, waitFor, get, feed, microphone }) {
  const packet = result.booking_playback;
  const ackForOffer = () => acks.find(({ body }) => body.response_id === result.response_id);
  const state = (await get(apiPath)).state_snapshot;
  assert.equal(state.current_confirmation_request_id, packet.confirmation_request_id);
  assert.ok(state.route.confirmed);
  assert.match(state.route.pickup.display_address, /nhà hát lớn/iu);
  assert.match(state.route.dropoff.display_address, /hồ hoàn kiếm/iu);
  const offer = await get(api + '/api/v1/confirmation-requests/' + packet.confirmation_request_id);
  assert.equal(offer.status, 'PENDING');
  const sent = await waitFor(() => trace().find((e) => e.event === 'native_booking_sent' && e.response_id === result.response_id),
    'finite booking offer was not sent');
  await page.waitForFunction(() => window.qaRendered.length > 0, undefined, { timeout: 15000 });
  const binding = { ...packet };
  delete binding.type;
  const ack = { ...binding, session_id: session.session_id, last_chunk_index: sent.frames - 1 };
  const postAck = (body) => fetch(ackPath, { method: 'POST', headers: { ...headers, 'Content-Type': 'application/json' },
    body: JSON.stringify(body) });
  const scope = "'" + callId + "'";
  const inspect = async () => {
    const { stdout } = await run('docker', ['exec', 'gsm08-rtc-pg', 'psql', '-U', 'postgres', '-d', 'gsm08_rtc', '-Atc', `
      SELECT json_build_object('bookings',(SELECT count(*) FROM bookings WHERE call_session_id=${scope}),
        'fare',(SELECT fare_vnd FROM bookings WHERE call_session_id=${scope}),
        'mode',(SELECT dispatch_mode FROM bookings WHERE call_session_id=${scope}),
        'status',(SELECT status FROM bookings WHERE call_session_id=${scope}),
        'offer',(SELECT confirmation_request_id FROM bookings WHERE call_session_id=${scope}),
        'pickup',(SELECT q.pickup->>'display_address' FROM bookings b JOIN quotes q ON q.id=b.quote_id WHERE b.call_session_id=${scope}),
        'dropoff',(SELECT q.dropoff->>'display_address' FROM bookings b JOIN quotes q ON q.id=b.quote_id WHERE b.call_session_id=${scope}),
        'presentations',(SELECT count(*) FROM call_events WHERE call_session_id=${scope}
          AND event_type='internal.presentation.completed' AND payload_redacted->>'purpose'='BOOKING'),
        'proofs',(SELECT count(*) FROM call_events p JOIN call_events f ON f.call_session_id=p.call_session_id
          AND f.seq>p.seq AND f.context_revision=p.context_revision AND f.audio_epoch=p.audio_epoch
          AND f.payload_redacted->>'presentation_event_id'=p.id::text WHERE p.call_session_id=${scope}
          AND p.event_type='internal.presentation.completed' AND f.event_type='internal.customer.final'
          AND p.payload_redacted->>'response_id'='${result.response_id}'
          AND p.payload_redacted->>'confirmation_request_id'='${packet.confirmation_request_id}'
          AND p.payload_redacted->>'playback_id'='${packet.playback_id}'
          AND p.payload_redacted->>'speech_generation'='${result.generation}'
          AND p.payload_redacted->>'frames'='${sent.frames}'
          AND p.payload_redacted->>'rtc_session_id'='${session.session_id}'
          AND f.payload_redacted->>'rtc_session_id'='${session.session_id}'
          AND p.payload_redacted->>'playback_source'='NATIVE_RTC'
          AND f.payload_redacted->>'playback_source'='NATIVE_RTC'
          AND f.payload_redacted->>'decision'='CONFIRM'),
        'commands',(SELECT count(*) FROM idempotency_records i JOIN confirmation_requests c ON c.id=i.key
          WHERE i.operation='CREATE_BOOKING' AND c.call_session_id=${scope}),
        'successful_commands',(SELECT count(*) FROM idempotency_records i JOIN bookings b ON b.idempotency_record_id=i.id
          WHERE i.operation='CREATE_BOOKING' AND i.status='SUCCEEDED' AND b.call_session_id=${scope}));
    `], { timeout: 10000 });
    return JSON.parse(stdout);
  };
  const initial = await inspect();
  assert.equal(initial.bookings, 0);
  if (bookingCase === 'interrupted') {
    assert.equal((await postAck(ack)).status, 409, 'Early ACK accepted');
    await feed('book_explicit');
    const cut = await waitFor(() => trace().find((e) => e.event === 'native_reply_finished' && e.response_id === result.response_id),
      'The finite booking playback did not stop');
    assert.equal(cut.interrupted, true);
    await waitFor(() => trace().find((e) => e.event === 'native_graph_result' && e.generation > result.generation),
      'Early spoken consent did not reach the graph');
    assert.equal(ackForOffer(), undefined);
    assert.equal((await postAck(ack)).status, 409);
    const db = await inspect();
    assert.deepEqual([db.bookings, db.presentations, db.proofs, db.commands], [0, 0, 0, 0]);
    return { bookingCase, callId, db, capture: microphone.settings, earlyAck: 409, interrupted: true };
  }
  if (bookingCase === 'replay') {
    assert.equal((await postAck({ ...ack, context_revision: ack.context_revision + 1 })).status, 409);
  }
  const acknowledged = await waitFor(ackForOffer, 'Browser never acknowledged the completed offer');
  assert.deepEqual(acknowledged, { status: 200, body: ack });
  const rendered = await page.evaluate(() => window.qaRendered.at(-1));
  assert.ok(rendered.ended && rendered.peak > .002);
  assert.equal(Math.round(rendered.duration * 50), sent.frames);
  if (bookingCase === 'replay') assert.equal((await postAck(ack)).status, 409);
  await sleep(500);
  const audioStart = await page.evaluate(() => window.qaOutput.agentFrames.length);
  await feed('book_explicit');
  const booked = await waitFor(() => trace().find((e) => e.event === 'native_graph_result' && e.booking_finished),
    'Explicit consent did not create a booking');
  await waitFor(() => trace().find((e) => e.event === 'native_reply_finished' && e.response_id === booked.response_id && !e.interrupted),
    'Spoken booking confirmation did not finish');
  await page.waitForFunction((offset) => window.qaOutput.agentFrames.slice(offset)
    .filter(([, rms]) => rms >= .002).length >= 15, audioStart);
  const db = await inspect();
  assert.deepEqual([db.bookings, db.presentations, db.proofs, db.commands, db.successful_commands], [1, 1, 1, 1, 1]);
  assert.deepEqual([db.mode, db.status, db.fare, db.offer], ['SIMULATED', 'CONFIRMED', offer.amount_vnd, offer.id ?? packet.confirmation_request_id]);
  assert.match(db.pickup, /nhà hát lớn/iu);
  assert.match(db.dropoff, /hồ hoàn kiếm/iu);
  if (bookingCase === 'replay') {
    assert.equal((await postAck(ack)).status, 409);
    assert.deepEqual(await inspect(), db);
  }
  return { bookingCase, callId, db, rendered, capture: microphone.settings, replay: bookingCase === 'replay' ? 409 : null };
}
