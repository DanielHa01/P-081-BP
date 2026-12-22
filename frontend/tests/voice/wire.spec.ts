import { randomUUID } from 'node:crypto';
import { expect, test, type Page, type WebSocketRoute } from '@playwright/test';
import examples from '../../../docs/contracts/reference/examples.json' with { type: 'json' };

type Json = Record<string, unknown>;
type Frame = { version: string; type: string; call_session_id: string; payload: Json };
type DrainWindow = Window & { voiceDrainFixture: { ended: number; checks: number; blocked: boolean } };
type PlaybackClockWindow = Window & { voicePlaybackClock: { now?: number; starts: number[] } };
type MicFixtureWindow = Window & { fixtureMicTrack: MediaStreamTrack };
const socketUrl = 'ws://127.0.0.1:58082/api/v1/voice-stream';
const fixture = (name: string) => structuredClone(examples.fixtures.find((item) => item.name === name)!.value) as { data: Json; meta: Json };

async function openVoiceFixture(page: Page) {
  await page.route('**/ready', route => route.fulfill({
    headers: { 'Access-Control-Allow-Origin': route.request().headers().origin ?? '*' },
    json: { status: 'ready', capabilities: { human_audio_available: true, ai_voice_available: true, voice_endpoint_origin: 'ws://127.0.0.1:58082' } },
  }));
  await page.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = async () => {
      const context = new AudioContext({ sampleRate: 16000 });
      const tone = context.createOscillator();
      const gain = context.createGain();
      const output = context.createMediaStreamDestination();
      gain.gain.value = .03;
      tone.connect(gain).connect(output);
      tone.start();
      await context.resume();
      Object.defineProperty(window, 'fixtureMicGain', { configurable: true, value: gain.gain });
      Object.defineProperty(window, 'fixtureMicTrack', { configurable: true, value: output.stream.getAudioTracks()[0] });
      return output.stream;
    };
  });
  const call = fixture('03_call_snapshot');
  const callId = String(call.data.call_session_id);
  const login = { meta: call.meta, data: { access_token: 'synthetic-voice-rest-token', token_type: 'Bearer', expires_in: 900,
    user: { user_id: randomUUID(), display_name: 'Khách kiểm thử', role: 'CUSTOMER' } } };
  const socketMessages: Frame[] = [];
  const sessions: WebSocketRoute[] = [];
  let tickets = 0;
  let restored = 0;
  let replayed = 0;
  const ephemeralTicket = () => `synthetic-test-voice-ticket-${tickets}`;
  await page.route('**/api/v1/**', async (route) => {
    const request = route.request();
    const headers = {
      'Access-Control-Allow-Origin': request.headers().origin ?? 'http://127.0.0.1:5188',
      'Access-Control-Allow-Headers': 'Authorization, Content-Type, Idempotency-Key',
      'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
    };
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    const path = new URL(request.url()).pathname;
    let json;
    if (path.endsWith('/auth/login')) json = login;
    else if (path.endsWith('/stream-tickets')) {
      tickets++;
      json = { meta: call.meta, data: {
        ticket: ephemeralTicket(), expires_at: new Date(Date.now() + 30_000).toISOString(), websocket_url: socketUrl,
        call_session_id: callId, participant_role: 'CUSTOMER', resume_after_seq: 0,
      } };
    } else if (path.endsWith('/events')) {
      replayed++;
      json = { meta: call.meta, data: { events: [], next_after_seq: 1, has_more: false, resync_required: false } };
    } else if (path.endsWith('/calls')) json = call;
    else if (path.endsWith(callId)) { restored++; json = call; }
    else return route.fulfill({ status: 404, headers });
    return route.fulfill({ headers, json });
  });
  function send(socket: WebSocketRoute, type: string, payload: Json, options: { seq?: number; eventId?: string; callId?: string } = {}) {
    socket.send(JSON.stringify({
      version: '1.0', type, event_id: options.eventId ?? randomUUID(), call_session_id: options.callId ?? callId,
      occurred_at: new Date().toISOString(), seq: options.seq, payload,
    }));
  }
  await page.routeWebSocket(socketUrl, (socket) => {
    sessions.push(socket);
    socket.onMessage((raw) => {
      const message = JSON.parse(String(raw)) as Frame;
      socketMessages.push(message);
      if (message.type === 'client.session.start') {
        expect(message.payload.ticket).toBe(ephemeralTicket());
        expect(message.call_session_id).toBe(callId);
        expect(socket.url()).toBe(socketUrl);
        send(socket, 'server.session.ready', {
          actor_role: 'CUSTOMER', controller: 'AGENT', context_revision: 0, audio_epoch: tickets - 1,
          last_event_seq: tickets - 1, replay_status: 'OK', codec: 'pcm_s16le', sample_rate_hz: 16000, channels: 1, frame_ms: 20,
        });
      }
    });
  });
  await page.goto('/dev/login', { waitUntil: 'domcontentloaded' });
  await page.getByLabel('Email').fill('fixture@example.test');
  await page.getByLabel('Mật khẩu').fill('synthetic-password');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await page.getByRole('button', { name: 'Bắt đầu cuộc gọi', exact: true }).click();
  await expect(page.getByText('Mic đang thu âm', { exact: true })).toHaveCount(0);
  const dock = page.locator('.pet-control-dock');
  const dockBefore = await dock.boundingBox();
  await page.getByRole('button', { name: 'Bật microphone', exact: true }).click();
  await expect(page.getByText('Mic đang thu âm', { exact: true })).toBeVisible();
  const count = (type: string) => socketMessages.filter((message) => message.type === type).length;
  await expect.poll(() => count('client.audio.append')).toBeGreaterThan(2);
  return { socketMessages, sessions, send, count, dock, dockBefore, replay: () => ({ restored, replayed, tickets }) };
}

test('fake microphone uses the ticket handshake, PCM, durable replay and bounded reconnect', async ({ page }) => {
  const { socketMessages, sessions, send, count, dock, dockBefore, replay } = await openVoiceFixture(page);
  expect(await dock.boundingBox()).toEqual(dockBefore);
  const micLevel = () => page.locator('.call-main').evaluate((element) => Number((element as HTMLElement).style.getPropertyValue('--mic-level')));
  await expect.poll(micLevel).toBeGreaterThan(0);
  const quiet = await micLevel();
  expect(quiet).toBeLessThan(.2);
  const setGain = (value: number) => page.evaluate((level) => { (window as unknown as { fixtureMicGain: AudioParam }).fixtureMicGain.value = level; }, value);
  await setGain(.25);
  await expect.poll(micLevel).toBeGreaterThan(quiet * 3);
  await setGain(0);
  await expect.poll(micLevel).toBe(0);
  await expect(page.getByText('Mic đang thu âm', { exact: true })).toBeVisible();
  await setGain(.03);
  const first = socketMessages.find((message) => message.type === 'client.audio.append')!;
  expect(first.payload.chunk_index).toBe(0);
  expect(Buffer.from(String(first.payload.pcm_s16le_base64), 'base64')).toHaveLength(640);
  expect(socketMessages[0].type).toBe('client.session.start');
  const socket = sessions[0];
  const turnId = first.payload.turn_id;
  send(socket, 'server.transcript.partial', { turn_id: turnId, text: 'Ga Hà Nội…' });
  await expect(page.getByText('Đang nhận dạng · Ga Hà Nội…')).toBeVisible();
  await page.getByRole('button', { name: 'Kết thúc lượt nói' }).click();
  await expect.poll(() => count('client.audio.commit')).toBe(1);
  await expect.poll(micLevel).toBe(0);
  const final = { turn_id: turnId, message_id: randomUUID(), speaker: 'CUSTOMER', text_redacted: 'Đến Ga Hà Nội.', confidence: .95 };
  const eventId = randomUUID();
  send(socket, 'server.transcript.final', final, { seq: 1, eventId, callId: randomUUID() });
  send(socket, 'server.transcript.final', final, { seq: 1 });
  send(socket, 'server.transcript.final', final, { seq: 1 });
  await expect(page.getByText('Đến Ga Hà Nội.', { exact: true })).toHaveCount(1);
  const responseId = randomUUID();
  const pcm = Buffer.alloc(640).toString('base64');
  send(socket, 'server.response.started', { response_id: responseId, audio_epoch: 0, kind: 'AGENT_TTS' });
  for (let chunk = 0; chunk < 50; chunk++) {
    send(socket, 'server.audio.chunk', { response_id: responseId, audio_epoch: 0, chunk_index: chunk, pcm_s16le_base64: pcm });
  }
  await expect(page.locator('.voice-mascot')).toHaveAttribute('data-speaking', 'true');
  expect(count('client.playback.finished')).toBe(0);
  send(socket, 'server.response.finished', { response_id: responseId, audio_epoch: 0, last_chunk_index: 49 });
  await expect.poll(() => count('client.playback.finished')).toBe(1);
  await expect(page.locator('.voice-mascot')).toHaveAttribute('data-speaking', 'false');
  const mapStage = page.locator('.route-stage');
  const bounds = await mapStage.boundingBox();
  await socket.close();
  await expect.poll(() => sessions.length).toBe(2);
  await expect(page.getByText('Mic đang tắt', { exact: true })).toBeVisible();
  const reconnectToast = page.getByText('Đã kết nối lại cuộc gọi', { exact: true });
  await expect(reconnectToast).toBeVisible();
  expect(await mapStage.boundingBox()).toEqual(bounds);
  await expect(reconnectToast).toHaveCount(0, { timeout: 6000 });
  expect(replay().restored).toBeGreaterThan(0);
  expect(replay().replayed).toBe(1);
  expect(socketMessages.filter((message) => message.type === 'client.session.start').map((message) => message.payload.resume_after_seq)).toEqual([0, 1]);
  const before = count('client.audio.start');
  send(sessions[1], 'server.response.started', { response_id: randomUUID(), audio_epoch: 0, kind: 'AGENT_TTS' });
  await expect(page.getByText('Mic đang tắt', { exact: true })).toBeVisible();
  expect(count('client.audio.start')).toBe(before);
  await sessions[1].close();
  await expect(page.getByText('Đã mất kết nối thoại. Vui lòng thử lại.')).toBeVisible();
  expect(replay().tickets).toBe(2);
  await page.evaluate(() => Object.defineProperty(navigator.mediaDevices, 'getUserMedia', {
    configurable: true, value: () => Promise.reject(new DOMException('Synthetic permission rejection', 'NotAllowedError')),
  }));
  await page.getByRole('button', { name: 'Thử lại kết nối thoại' }).click();
  await expect(page.getByText(/Không mở được microphone/)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Gặp nhân viên hỗ trợ' })).toBeEnabled();
  expect(replay().tickets).toBe(2);
});

async function checkContinuousCapture(page: Page, cancelFirst: boolean) {
  const { socketMessages, sessions, send, count } = await openVoiceFixture(page);
  const socket = sessions[0];
  const firstTurn = socketMessages.find((message) => message.type === 'client.audio.start')!.payload.turn_id;
  send(socket, 'server.transcript.final', {
    turn_id: firstTurn, message_id: randomUUID(), speaker: 'CUSTOMER', text_redacted: 'Đón tại Hồ Gươm.', confidence: null,
  }, { seq: 1 });
  await expect.poll(() => count('client.audio.start')).toBe(2);
  const nextTurn = socketMessages.filter((message) => message.type === 'client.audio.start')[1].payload.turn_id;
  expect(nextTurn).not.toBe(firstTurn);
  const appended = () => socketMessages.filter((message) =>
    message.type === 'client.audio.append' && message.payload.turn_id === nextTurn).length;
  const response = randomUUID();
  const pcm = Buffer.alloc(640).toString('base64');
  send(socket, 'server.response.started', { response_id: response, audio_epoch: 0, kind: 'AGENT_TTS' });
  for (let index = 0; index < 60; index++) {
    send(socket, 'server.audio.chunk', { response_id: response, audio_epoch: 0, chunk_index: index, pcm_s16le_base64: pcm });
  }
  send(socket, 'server.response.finished', { response_id: response, audio_epoch: 0, last_chunk_index: 59 });
  await expect(page.getByText('Trợ lý đang trả lời', { exact: true })).toBeVisible();
  await expect(page.locator('.voice-mascot')).toHaveAttribute('data-speaking', 'true');
  const during = appended();
  await expect.poll(appended).toBeGreaterThan(during);

  send(socket, 'server.input.started', { turn_id: nextTurn, speaker: 'CUSTOMER' });
  const state = (seq: number) => send(socket, 'server.state.updated', { resource: 'CALL', context_revision: 0, audio_epoch: 1 }, { seq });
  const cancel = (seq: number) => send(socket, 'server.audio.cancelled', { response_id: response, audio_epoch: 1, reason: 'BARGE_IN' }, { seq });
  if (cancelFirst) { cancel(2); state(3); }
  else { state(2); cancel(3); }
  send(socket, 'server.audio.chunk', { response_id: response, audio_epoch: 0, chunk_index: 60, pcm_s16le_base64: pcm });
  await expect(page.getByText('Mic đang thu âm', { exact: true })).toBeVisible();
  await expect(page.locator('.voice-mascot')).toHaveAttribute('data-speaking', 'false');
  const afterCancel = appended();
  await expect.poll(appended).toBeGreaterThan(afterCancel);
  expect(count('client.audio.start')).toBe(2);
  expect(count('client.audio.commit')).toBe(0);
  send(socket, 'server.transcript.final', {
    turn_id: nextTurn, message_id: randomUUID(), speaker: 'CUSTOMER', text_redacted: 'Khoan, đổi điểm đón.', confidence: null,
  }, { seq: 4 });
  await expect(page.getByText('Khoan, đổi điểm đón.', { exact: true })).toBeVisible();
  await expect.poll(() => count('client.audio.start')).toBe(3);

  const newResponse = randomUUID();
  send(socket, 'server.response.started', { response_id: newResponse, audio_epoch: 1, kind: 'AGENT_TTS' });
  for (let index = 0; index < 60; index++) {
    send(socket, 'server.audio.chunk', { response_id: newResponse, audio_epoch: 1, chunk_index: index, pcm_s16le_base64: pcm });
  }
  send(socket, 'server.response.finished', { response_id: newResponse, audio_epoch: 1, last_chunk_index: 59 });
  await expect(page.getByText('Trợ lý đang trả lời', { exact: true })).toBeVisible();
  await expect.poll(() => count('client.playback.finished')).toBe(1);
  expect(socketMessages.find((message) => message.type === 'client.playback.finished')!.payload.response_id).toBe(newResponse);
  expect(count('client.audio.commit')).toBe(0);
  await expect(page.locator('.voice-mascot')).toHaveAttribute('data-speaking', 'false');
  await page.getByRole('button', { name: 'Tắt mic', exact: true }).click();
  const lastAppend = count('client.audio.append');
  await expect.poll(() => page.locator('.call-main').evaluate((element) => (element as HTMLElement).style.getPropertyValue('--mic-level'))).toBe('0');
  expect(count('client.audio.append')).toBe(lastAppend);
  expect(count('client.audio.commit')).toBe(0);
}

test('empty recognition recovers only PCM from the still-open microphone turn', { tag: '@continuous' }, async ({ page }) => {
  const { socketMessages, sessions, send, count } = await openVoiceFixture(page);
  const socket = sessions[0];
  const first = socketMessages.find((frame) => frame.type === 'client.audio.start')!.payload.turn_id;
  const repeat = (message = 'Nói lại nhé.') => send(socket, 'server.error', { code: 'REPEAT_UTTERANCE', message,
    recovery_action: 'REPEAT_UTTERANCE', retryable: false, trace_id: randomUUID() });
  send(socket, 'server.input.retry', { turn_id: first });
  repeat();
  await expect.poll(() => count('client.audio.start')).toBe(2);
  const second = socketMessages.filter((frame) => frame.type === 'client.audio.start')[1].payload;
  expect(second.continuation_of).toBe(first);
  send(socket, 'server.input.retry', { turn_id: second.turn_id });
  await page.getByRole('button', { name: 'Tắt mic', exact: true }).click();
  const mutedNotice = 'Mic đã tắt. Bác có thể bật để nói lại.';
  repeat(mutedNotice);
  await expect(page.getByText(mutedNotice, { exact: true })).toBeVisible();
  expect(count('client.audio.start')).toBe(2);
  await page.getByRole('button', { name: 'Bật microphone', exact: true }).click();
  await expect.poll(() => count('client.audio.start')).toBe(3);
  expect(socketMessages.filter((frame) => frame.type === 'client.audio.start')[2].payload.continuation_of).toBeUndefined();
});

test('server endpoint preserves capture when state precedes cancellation', { tag: '@continuous' }, async ({ page }) => {
  await checkContinuousCapture(page, false);
});

test('server endpoint resumes continuous capture on the same enabled track', { tag: '@continuous' }, async ({ page }) => {
  const { socketMessages, sessions, send, count } = await openVoiceFixture(page);
  const track = await page.evaluateHandle(() => (window as MicFixtureWindow).fixtureMicTrack);
  const turnId = socketMessages.find((message) => message.type === 'client.audio.start')!.payload.turn_id;
  await expect(page.getByRole('button', { name: 'Gửi lượt nói', exact: true })).toHaveCount(0);
  expect(await track.evaluate((input) => input.enabled)).toBe(true);

  send(sessions[0], 'server.transcript.final', {
    turn_id: turnId, message_id: randomUUID(), speaker: 'CUSTOMER', text_redacted: 'Đúng rồi.', confidence: null,
  }, { seq: 1 });
  await expect.poll(() => count('client.audio.start')).toBe(2);
  const next = socketMessages.filter((message) => message.type === 'client.audio.start')[1].payload.turn_id;
  expect(next).not.toBe(turnId);
  await expect.poll(() => socketMessages.some((message) => message.type === 'client.audio.append' && message.payload.turn_id === next)).toBe(true);
  expect(await page.evaluate((input) => input === (window as MicFixtureWindow).fixtureMicTrack && input.enabled, track)).toBe(true);
  expect(count('client.audio.commit')).toBe(0);
});

test('confirmation waits for its own playback receipt and recovers an empty automatic turn', { tag: '@continuous' }, async ({ page }) => {
  const { sessions, send, count } = await openVoiceFixture(page);
  const socket = sessions[0];
  const id = randomUUID();
  const event = { response_id: id, audio_epoch: 0 };
  send(socket, 'server.response.started', { ...event, kind: 'AGENT_TTS' });
  const feedback = { ...event, context_revision: 0 };
  send(socket, 'server.input.confirmation', { ...feedback, status: 'READING' });
  await expect(page.getByText('Chờ trợ lý đọc xong để xác nhận')).toBeVisible();
  send(socket, 'server.audio.chunk', { ...event, chunk_index: 0, pcm_s16le_base64: Buffer.alloc(640).toString('base64') });
  send(socket, 'server.response.finished', { ...event, last_chunk_index: 0 });
  await expect.poll(() => count('client.playback.finished')).toBe(1);
  send(socket, 'server.input.confirmation', { ...feedback, response_id: randomUUID(), status: 'READY' });
  await expect(page.getByText('Chờ trợ lý đọc xong để xác nhận')).toBeVisible();
  await expect(page.getByText('Mời bác trả lời xác nhận')).toHaveCount(0);
  send(socket, 'server.input.confirmation', { ...feedback, status: 'READY' });
  await expect(page.getByText('Mời bác trả lời xác nhận')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Gửi lượt nói' })).toHaveCount(0);
  send(socket, 'server.error', { code: 'REPEAT_CONFIRMATION', message: 'Chưa nghe rõ. Bạn nói lại nhé.',
    recovery_action: 'REPEAT_UTTERANCE', retryable: false, trace_id: randomUUID() });
  await expect(page.getByText('Mời bác trả lời xác nhận')).toBeVisible();
  await expect.poll(() => count('client.audio.start')).toBe(2);
  expect(count('client.audio.commit')).toBe(0);
  send(socket, 'server.error', { code: 'VOICE_TURN_FAILED', message: 'Chưa xử lý được câu nói. Bạn có thể nói lại hoặc nhập tay.',
    recovery_action: 'REPEAT_UTTERANCE', retryable: false, trace_id: randomUUID() });
  await expect(page.getByText('Mời bác trả lời xác nhận')).toHaveCount(0);
  await expect(page.getByText('Lượt xác nhận chưa thành công. Bác có thể yêu cầu đọc lại thông tin.')).toBeVisible();
  const changed = { ...feedback, response_id: randomUUID(), context_revision: 1 };
  const nextAudio = { response_id: changed.response_id, audio_epoch: 0 };
  send(socket, 'server.response.started', { ...nextAudio, kind: 'AGENT_TTS' });
  send(socket, 'server.input.confirmation', { ...changed, status: 'READING' });
  send(socket, 'server.audio.chunk', { ...nextAudio, chunk_index: 0, pcm_s16le_base64: Buffer.alloc(640).toString('base64') });
  send(socket, 'server.response.finished', { ...nextAudio, last_chunk_index: 0 });
  await expect.poll(() => count('client.playback.finished')).toBe(2);
  send(socket, 'server.input.confirmation', { ...changed, status: 'UNAVAILABLE' });
  await expect(page.getByText('Thông tin xác nhận đã thay đổi. Bác có thể yêu cầu đọc lại.')).toBeVisible();
  await expect(page.getByText('Chờ trợ lý đọc xong để xác nhận')).toHaveCount(0);
});

test('server endpoint preserves capture when cancellation precedes state', { tag: '@continuous' }, async ({ page }) => {
  await checkContinuousCapture(page, true);
});

test('foreground recovery keeps microphone and accepted turn status independent', { tag: '@continuous' }, async ({ page }) => {
  const { socketMessages, sessions, send, count } = await openVoiceFixture(page);
  const socket = sessions[0];
  const turn = socketMessages.find((message) => message.type === 'client.audio.start')!.payload.turn_id;
  send(socket, 'server.input.started', { turn_id: turn, speaker: 'CUSTOMER' });
  await expect(page.getByText('Đã nghe tiếng nói · Đang nhận dạng', { exact: true })).toBeVisible();
  send(socket, 'server.transcript.final', {
    turn_id: turn, message_id: randomUUID(), speaker: 'CUSTOMER', text_redacted: '[redacted]', confidence: null,
  }, { seq: 1 });
  await expect.poll(() => count('client.audio.start')).toBe(2);
  await expect(page.getByText('Đã nhận lời nói · Đang xử lý', { exact: true })).toBeVisible();
  const setHidden = (hidden: boolean) => page.evaluate((value) => {
    Object.defineProperty(document, 'hidden', { configurable: true, value });
    document.dispatchEvent(new Event('visibilitychange'));
  }, hidden);
  await setHidden(true);
  await expect(page.getByText('Mic tạm dừng khi tab ẩn', { exact: true })).toBeVisible();
  await expect(page.getByText('Đã nhận lời nói · Đang xử lý', { exact: true })).toBeVisible();
  await setHidden(false);
  await expect.poll(() => count('client.audio.start')).toBe(3);
  await expect(page.getByText('Mic đang thu âm', { exact: true })).toBeVisible();
  await expect(page.getByText('Đã nhận lời nói · Đang xử lý', { exact: true })).toBeVisible();
});

test('recoverable TTS failure keeps capture connected for the next utterance', { tag: '@continuous' }, async ({ page }) => {
  const { socketMessages, sessions, send, count } = await openVoiceFixture(page);
  const socket = sessions[0];
  const firstTurn = socketMessages.find((message) => message.type === 'client.audio.start')!.payload.turn_id;
  send(socket, 'server.transcript.final', {
    turn_id: firstTurn, message_id: randomUUID(), speaker: 'CUSTOMER', text_redacted: 'Đón tại Hồ Gươm.', confidence: null,
  }, { seq: 1 });
  await expect.poll(() => count('client.audio.start')).toBe(2);
  const nextTurn = socketMessages.filter((message) => message.type === 'client.audio.start')[1].payload.turn_id;
  const failedResponse = randomUUID();
  send(socket, 'server.response.started', { response_id: failedResponse, audio_epoch: 0, kind: 'AGENT_TTS' });
  await expect(page.getByText('Đang chuẩn bị câu trả lời', { exact: true })).toBeVisible();
  send(socket, 'server.error', {
    code: 'TTS_FAILED', message: 'Không phát được lời đáp.', recovery_action: 'RETURN_TO_CALL',
    retryable: false, trace_id: randomUUID(),
  });

  await expect(page.getByText('Mic đang thu âm', { exact: true })).toBeVisible();
  await expect(page.getByRole('alert')).toContainText('Không phát được lời đáp.');
  const appends = count('client.audio.append');
  await expect.poll(() => count('client.audio.append')).toBeGreaterThan(appends);
  expect(count('client.audio.start')).toBe(2);
  expect(count('client.playback.finished')).toBe(0);
  expect(sessions).toHaveLength(1);

  send(socket, 'server.transcript.final', {
    turn_id: nextTurn, message_id: randomUUID(), speaker: 'CUSTOMER', text_redacted: 'Đến Ga Hà Nội.', confidence: null,
  }, { seq: 2 });
  await expect.poll(() => count('client.audio.start')).toBe(3);
  const nextResponse = randomUUID();
  const pcm = Buffer.alloc(640).toString('base64');
  send(socket, 'server.audio.chunk', { response_id: failedResponse, audio_epoch: 0, chunk_index: 0, pcm_s16le_base64: pcm });
  send(socket, 'server.response.finished', { response_id: failedResponse, audio_epoch: 0, last_chunk_index: 0 });
  send(socket, 'server.response.started', { response_id: nextResponse, audio_epoch: 0, kind: 'AGENT_TTS' });
  send(socket, 'server.audio.chunk', { response_id: nextResponse, audio_epoch: 0, chunk_index: 0, pcm_s16le_base64: pcm });
  send(socket, 'server.response.finished', { response_id: nextResponse, audio_epoch: 0, last_chunk_index: 0 });
  await expect(page.getByText('Không phát được lời đáp.', { exact: false })).toHaveCount(0);
  await expect.poll(() => count('client.playback.finished')).toBe(1);
  expect(socketMessages.find((message) => message.type === 'client.playback.finished')!.payload.response_id).toBe(nextResponse);
});

test('TTS plays through an initial packet stall and preserves contiguous scheduling afterward', { tag: '@continuous' }, async ({ page }) => {
  await page.addInitScript(() => {
    const clock = { starts: [] } as PlaybackClockWindow['voicePlaybackClock'];
    (window as PlaybackClockWindow).voicePlaybackClock = clock;
    const currentTime = Object.getOwnPropertyDescriptor(BaseAudioContext.prototype, 'currentTime')!;
    Object.defineProperty(BaseAudioContext.prototype, 'currentTime', {
      ...currentTime,
      get() { return clock.now ?? currentTime.get!.call(this); },
    });
    const start = AudioBufferSourceNode.prototype.start;
    AudioBufferSourceNode.prototype.start = function (...args: Parameters<typeof start>) {
      if (clock.now !== undefined) clock.starts.push(args[0] ?? 0);
      return start.apply(this, args);
    };
  });
  const { sessions, send } = await openVoiceFixture(page);
  const socket = sessions[0];
  const responseId = randomUUID();
  const pcm = Buffer.alloc(640).toString('base64');
  const now = (seconds: number) => page.evaluate((t) => { (window as PlaybackClockWindow).voicePlaybackClock.now = t; }, seconds);
  const starts = () => page.evaluate(() => (window as PlaybackClockWindow).voicePlaybackClock.starts);

  const initialTime = 30;
  const ttsBufferLead = 0.65;
  await now(initialTime);
  send(socket, 'server.response.started', { response_id: responseId, audio_epoch: 0, kind: 'AGENT_TTS' });
  const chunk = (index: number) =>
    send(socket, 'server.audio.chunk', { response_id: responseId, audio_epoch: 0, chunk_index: index, pcm_s16le_base64: pcm });
  // Exercise a partial startup burst before delayed delivery of the remaining frames.
  for (let index = 0; index < 5; index++) chunk(index);
  await expect.poll(async () => (await starts()).length).toBe(5);
  send(socket, 'server.error', {
    code: 'WAIT_FOR_AGENT', message: 'Đợi trợ lý nói xong rồi hãy nói lại.',
    recovery_action: 'REPEAT_UTTERANCE', retryable: false, trace_id: randomUUID(),
  });
  await expect(page.getByText('Đợi trợ lý nói xong rồi hãy nói lại.', { exact: true })).toBeVisible();

  // The 650 ms startup buffer covers this delivery stall and preserves the queued start times.
  await now(initialTime + 0.145);
  chunk(5);
  await expect.poll(async () => (await starts()).length).toBe(6);
  const startTimes = await starts();
  expect(startTimes[5] - startTimes[4]).toBeCloseTo(0.02, 6);
  expect(startTimes[0] - initialTime).toBeCloseTo(ttsBufferLead, 6);

  const queuedEnd = startTimes[5] + 0.02;
  await now(queuedEnd - 0.01);
  chunk(6);
  await expect.poll(async () => (await starts())[6]).toBeCloseTo(queuedEnd, 6);

  const stalledTime = queuedEnd + 0.08;
  await now(stalledTime);
  chunk(7);
  await expect.poll(async () => (await starts())[7]).toBeCloseTo(stalledTime + ttsBufferLead, 6);
});

test('playback acknowledges device drain and discards an interrupted drain', { tag: '@continuous' }, async ({ page }) => {
  await page.addInitScript(() => {
    const fixture = { ended: 0, checks: 0, blocked: true };
    (window as DrainWindow).voiceDrainFixture = fixture;
    const createSource = AudioContext.prototype.createBufferSource;
    AudioContext.prototype.createBufferSource = function () {
      const source = createSource.call(this);
      source.addEventListener('ended', () => { fixture.ended++; });
      return source;
    };
    const getTimestamp = AudioContext.prototype.getOutputTimestamp;
    AudioContext.prototype.getOutputTimestamp = function () {
      fixture.checks++;
      return fixture.blocked ? { contextTime: 0, performanceTime: performance.now() } : getTimestamp.call(this);
    };
  });
  const { socketMessages, sessions, send, count } = await openVoiceFixture(page);
  const socket = sessions[0];
  const pcm = Buffer.alloc(640).toString('base64');
  function play(audioEpoch: number) {
    const id = randomUUID();
    send(socket, 'server.response.started', { response_id: id, audio_epoch: audioEpoch, kind: 'AGENT_TTS' });
    send(socket, 'server.audio.chunk', { response_id: id, audio_epoch: audioEpoch, chunk_index: 0, pcm_s16le_base64: pcm });
    send(socket, 'server.response.finished', { response_id: id, audio_epoch: audioEpoch, last_chunk_index: 0 });
    return id;
  }

  const interrupted = play(0);
  await page.waitForFunction(() => (window as DrainWindow).voiceDrainFixture.ended === 1);
  await expect.poll(async () => ({
    ack: count('client.playback.finished'),
    deviceChecked: await page.evaluate(() => (window as DrainWindow).voiceDrainFixture.checks > 0),
  })).toEqual({ ack: 0, deviceChecked: true });
  await page.getByRole('button', { name: 'Ngắt phản hồi', exact: true }).click();
  await expect.poll(() => count('client.interrupt')).toBe(1);
  expect(socketMessages.find((message) => message.type === 'client.interrupt')?.payload).toMatchObject({
    response_id: interrupted, audio_epoch: 0,
  });
  send(socket, 'server.audio.cancelled', { response_id: interrupted, audio_epoch: 1, reason: 'BARGE_IN' }, { seq: 1 });
  await expect(page.getByText('Mic đang thu âm', { exact: true })).toBeVisible();

  const fullyPlayed = play(1);
  await page.waitForFunction(() => (window as DrainWindow).voiceDrainFixture.ended === 2);
  expect(count('client.playback.finished')).toBe(0);
  await page.evaluate(() => { (window as DrainWindow).voiceDrainFixture.blocked = false; });
  await expect.poll(() => count('client.playback.finished')).toBe(1);
  expect(socketMessages.find((message) => message.type === 'client.playback.finished')!.payload.response_id).toBe(fullyPlayed);
  expect(socketMessages.some((message) => message.type === 'client.playback.finished' && message.payload.response_id === interrupted)).toBe(false);
});


test('browser reports negotiated receive and device timing in wire order', { tag: '@continuous' }, async ({ page }) => {
  const { socketMessages, sessions, send } = await openVoiceFixture(page);
  const socket = sessions[0];
  const turn = socketMessages.find(message => message.type === 'client.audio.start')!;
  const response = randomUUID();
  send(socket, 'server.telemetry.ready', {});
  send(socket, 'server.telemetry.speech_end', {
    response_id: response, audio_epoch: 0, turn_id: turn.payload.turn_id, speech_end_sample: 640,
  });
  send(socket, 'server.response.started', { response_id: response, audio_epoch: 0, kind: 'AGENT_TTS' });
  send(socket, 'server.audio.chunk', {
    response_id: response, audio_epoch: 0, chunk_index: 0, pcm_s16le_base64: Buffer.alloc(640).toString('base64'),
  });
  send(socket, 'server.response.finished', { response_id: response, audio_epoch: 0, last_chunk_index: 0 });
  const telemetry = () => socketMessages.filter(message => message.type === 'client.telemetry.playback');
  await expect.poll(() => telemetry().map(message => message.payload.stage)).toEqual([
    'first_received', 'playback_started', 'playback_completed',
  ]);
  expect(telemetry()[0].payload).toMatchObject({
    response_id: response, clock: 'browser_monotonic', since_first_received_ms: 0,
  });
  expect(telemetry()[1].payload.clock).toBe('audio_output_estimate');
  expect(Number(telemetry()[1].payload.since_speech_end_ms)).toBeGreaterThan(600);
  expect(socketMessages.findIndex(message => message.type === 'client.playback.finished'))
    .toBeLessThan(socketMessages.indexOf(telemetry()[2]));
});
