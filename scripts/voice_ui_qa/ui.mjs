import { FRAME_SAMPLES, RATE, ResponseAudio, encodeFrame } from './audio.mjs';

const $ = (id) => document.getElementById(id);
const fileInput = $('wav');
const transcriptForm = $('transcript-form');
const transcriptInput = $('transcript');
const maxFrames = 1500;
const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
let session = null;
let startedAt = performance.now();

function addLine(list, label, content) {
  const line = document.createElement('li');
  const title = document.createElement('strong');
  title.textContent = label;
  line.append(title, document.createTextNode(' · ' + content));
  list.append(line);
  if (list.children.length > 300) list.firstElementChild.remove();
  list.scrollTop = list.scrollHeight;
}

function log(label, content = '') {
  addLine($('events'), ((performance.now() - startedAt) / 1000).toFixed(2) + 's', label + (content ? ' · ' + content : ''));
}

function status(message, error = false) {
  $('status').textContent = message;
  $('status').classList.toggle('error', error);
}

function active(s) {
  return session === s && !s.closing && !s.failed;
}

function controls() {
  const s = session;
  const canInput = s?.phase === 'ready' && s?.ws?.readyState === WebSocket.OPEN;
  $('start').disabled = !!s;
  $('end').disabled = !s?.id || s.closing;
  if (transcriptForm) {
    transcriptInput.disabled = !canInput;
    $('send-transcript').disabled = !canInput;
  } else {
    $('mic').disabled = !(canInput || s?.input?.mode === 'mic');
    $('mic').textContent = s?.input?.mode === 'mic' ? 'Chốt lượt mic' : 'Thu mic';
    $('send-wav').disabled = !(canInput && fileInput.files.length);
  }
}

function phase(s, next, message) {
  if (!active(s)) return;
  s.phase = next;
  status(message);
  controls();
}

async function api(s, path, method = 'GET', body) {
  const headers = { 'X-Voice-QA': '1' };
  if (s.token) headers.Authorization = 'Bearer ' + s.token;
  if (method === 'POST') {
    headers['Content-Type'] = 'application/json';
    headers['Idempotency-Key'] = crypto.randomUUID();
  }
  const response = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body),
    cache: 'no-store', signal: AbortSignal.timeout(10000) });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error((data.error?.code || data.detail || path) + ' (HTTP ' + response.status + ')');
  }
  return (await response.json()).data;
}

function send(s, type, payload, summary = '') {
  if (!active(s) || s.ws?.readyState !== WebSocket.OPEN) throw new Error('WebSocket đã đóng.');
  if (s.ws.bufferedAmount > 64 * 1024 && type === 'audio.append') {
    throw new Error('WebSocket gửi chậm. Lượt audio đã dừng.');
  }
  s.ws.send(JSON.stringify({ version: '1.0', type: 'client.' + type, event_id: crypto.randomUUID(),
    call_session_id: s.id, payload }));
  if (type !== 'audio.append' && type !== 'ping') log('↑ client.' + type, summary);
}

async function refresh(s) {
  const request = ++s.refresh;
  try {
    const result = await api(s, '/api/v1/calls/' + s.id);
    if (active(s) && request === s.refresh) {
      $('snapshot').textContent = JSON.stringify(result, null, 2);
    }
  } catch (error) {
    if (active(s)) log('GET trạng thái', error.message);
  }
}

function releaseMic(input) {
  if (input.node) {
    input.node.port.onmessage = null;
    input.node.port.close();
    input.node.disconnect();
  }
  input.source?.disconnect();
  input.stream?.getTracks().forEach((track) => track.stop());
}

function finishInput(s, commit) {
  const input = s.input;
  if (!input) return;
  s.input = null;
  releaseMic(input);
  if (commit && input.frames) {
    send(s, 'audio.commit', { turn_id: input.id, last_chunk_index: input.frames - 1 }, input.frames + ' khung');
  }
  controls();
  return input.frames;
}

function stopPlayback(s) {
  if (s.player) {
    s.player.onended = null;
    s.player.stop();
    s.player = null;
  }
  s.response = null;
  s.awaitingReady = null;
}

function showError(s, error) {
  if (!active(s)) return;
  s.failed = true;
  finishInput(s, false);
  stopPlayback(s);
  clearInterval(s.heartbeat);
  s.ws?.close();
  void s.audio?.close().catch(() => {});
  s.phase = 'failed';
  log('Lỗi client', error.message);
  status(error.message, true);
  controls();
}

function acknowledgeResponse(s, response, lastChunk) {
  if (!active(s) || s.response !== response || s.epoch !== response.epoch || document.hidden) return;
  s.player = null;
  s.response = null;
  log(transcriptForm ? 'Mô phỏng đã đọc lời đáp' : 'Audio phát xong');
  try {
    send(s, 'playback.finished', { response_id: response.id, audio_epoch: response.epoch, last_chunk_index: lastChunk });
    if (s.awaitingReady) status('Đang đợi backend xác nhận lời đọc.');
    else phase(s, 'ready', 'Sẵn sàng cho lượt tiếp theo.');
  } catch (error) {
    showError(s, error);
  }
}

function receive(s, event) {
  if (!active(s) || event.version !== '1.0' || event.call_session_id !== s.id || !event.payload) return;
  if (s.seen.has(event.event_id)) return;
  if (s.seen.size >= 4096) s.seen.delete(s.seen.values().next().value);
  s.seen.add(event.event_id);
  const p = event.payload;
  if (event.type !== 'server.audio.chunk' && event.type !== 'server.pong') {
    log('↓ ' + event.type, p.code || p.status || (p.last_chunk_index !== undefined ? (p.last_chunk_index + 1) + ' khung' : ''));
  }
  switch (event.type) {
    case 'server.session.ready':
      s.epoch = p.audio_epoch;
      phase(s, 'waiting', 'Đã kết nối. Đang đợi lời chào.');
      void refresh(s);
      break;
    case 'server.state.updated':
      if (Number.isInteger(p.audio_epoch) && p.audio_epoch > s.epoch) {
        s.epoch = p.audio_epoch;
        stopPlayback(s);
      }
      void refresh(s);
      break;
    case 'server.transcript.final':
      if (s.input?.id === p.turn_id) finishInput(s, false);
      phase(s, 'waiting', 'Backend đã nhận lượt nói. Đang đợi phản hồi.');
      break;
    case 'server.transcript.caption':
      if (typeof p.text === 'string' && p.audio_epoch === s.epoch) {
        addLine($('dialogue'), p.speaker === 'CUSTOMER' ? 'Bạn' : 'Agent', p.text);
        if (p.speaker === 'AGENT' && s.response && p.text.trim()) s.response.hasCaption = true;
      }
      break;
    case 'server.response.started':
      if (p.audio_epoch < s.epoch) return;
      stopPlayback(s);
      finishInput(s, false);
      s.epoch = p.audio_epoch;
      s.response = new ResponseAudio(p);
      phase(s, 'waiting', transcriptForm ? 'Đang nhận lời đáp.' : 'Đang nhận audio phản hồi.');
      break;
    case 'server.audio.chunk':
      s.response?.add(p);
      break;
    case 'server.response.finished': {
      const response = s.response;
      const frames = response?.finish(p);
      if (!frames) return;
      if (transcriptForm) {
        if (!response.hasCaption) throw new Error('Chưa nhận được chữ của lời đáp.');
        void refresh(s);
        requestAnimationFrame(() => requestAnimationFrame(() => acknowledgeResponse(s, response, p.last_chunk_index)));
        break;
      }
      const audio = s.audio.createBuffer(1, frames.length * FRAME_SAMPLES, RATE);
      frames.forEach((frame, index) => audio.copyToChannel(frame, 0, index * FRAME_SAMPLES));
      const player = s.audio.createBufferSource();
      player.buffer = audio;
      player.connect(s.audio.destination);
      s.player = player;
      player.onended = () => {
        if (s.player === player && s.audio.state === 'running') acknowledgeResponse(s, response, p.last_chunk_index);
      };
      phase(s, 'waiting', 'Đang phát phản hồi.');
      player.start();
      break;
    }
    case 'server.input.confirmation':
      if (p.status === 'READING' && s.response?.matches(p)) s.awaitingReady = p.response_id;
      if (s.awaitingReady === p.response_id && p.audio_epoch === s.epoch && p.status !== 'READING') {
        s.awaitingReady = null;
        phase(s, 'ready', p.status === 'READY' ? 'Lời đọc đã được xác nhận. Sẵn sàng cho lượt tiếp theo.' : 'Lời đọc đã hết hiệu lực.');
      }
      break;
    case 'server.audio.cancelled':
      if (p.audio_epoch > s.epoch || s.response?.matches(p)) {
        stopPlayback(s);
        phase(s, 'ready', 'Backend đã hủy phản hồi.');
      }
      if (Number.isInteger(p.audio_epoch)) s.epoch = Math.max(s.epoch, p.audio_epoch);
      break;
    case 'server.booking.updated':
      $('booking').textContent = 'Booking ' + p.status + ' · ' + (p.dispatch_mode || '') + ' · ' + (p.booking_code || '');
      void refresh(s);
      break;
    case 'server.handoff.updated':
      finishInput(s, false);
      stopPlayback(s);
      phase(s, 'waiting', 'Trạng thái chuyển tổng đài · ' + p.status);
      void refresh(s);
      break;
    case 'server.error':
      finishInput(s, false);
      stopPlayback(s);
      phase(s, 'ready', p.message || p.code);
      status(p.message || p.code, true);
      break;
  }
}

async function start() {
  if (session) return;
  const s = session = { phase: 'connecting', refresh: 0, seen: new Set() };
  for (const id of ['events', 'dialogue', 'snapshot', 'call-id', 'booking']) $(id).replaceChildren();
  startedAt = performance.now();
  phase(s, 'connecting', 'Đang mở phiên QA.');
  try {
    if (!transcriptForm) {
      s.audio = new AudioContext({ sampleRate: RATE });
      await s.audio.resume();
      if (s.audio.sampleRate !== RATE) throw new Error('Trình duyệt không hỗ trợ audio 16 kHz.');
    }
    const login = await api(s, './session', 'POST', {});
    if (!!transcriptForm !== (login.endpoint_mode === 'transcript')) {
      throw new Error('Trang này cần backend QA khớp với chế độ nhập.');
    }
    s.token = login.access_token;
    s.manual = login.endpoint_mode === 'manual';
    if (!transcriptForm) {
      $('profile').textContent = 'Backend QA · Đặt xe mô phỏng · ' +
        (s.manual ? 'Chốt lượt bằng nút' : 'Tự chốt khi im lặng');
    }
    const call = await api(s, '/api/v1/calls', 'POST', { voice_mode: 'LIVE', locale: 'vi-VN' });
    s.id = call.call_session_id;
    $('call-id').textContent = s.id;
    controls();
    const ticket = await api(s, '/api/v1/calls/' + s.id + '/stream-tickets', 'POST');
    if (!active(s)) return;
    const url = new URL(ticket.websocket_url);
    if (url.href !== location.origin.replace(/^http/, 'ws') + '/api/v1/voice-stream') {
      throw new Error('Ticket trỏ tới WebSocket ngoài backend QA này.');
    }
    s.ws = new WebSocket(url);
    s.ws.onopen = () => {
      if (!active(s)) return;
      send(s, 'session.start', { ticket: ticket.ticket, resume_after_seq: ticket.resume_after_seq });
      s.heartbeat = setInterval(() => {
        if (active(s) && s.ws.readyState === WebSocket.OPEN) send(s, 'ping', { nonce: crypto.randomUUID() });
      }, 15000);
    };
    s.ws.onmessage = ({ data }) => {
      try { receive(s, JSON.parse(data)); } catch (error) { showError(s, error); }
    };
    s.ws.onclose = ({ code }) => {
      if (active(s)) showError(s, new Error('WebSocket đã đóng · ' + code));
    };
  } catch (error) {
    showError(s, error);
    if (!s.id) {
      await s.audio?.close();
      session = null;
      controls();
    }
  }
}

function startInput(s, mode, devices = {}) {
  const input = { id: crypto.randomUUID(), mode, frames: 0, ...devices };
  s.input = input;
  phase(s, 'waiting', mode === 'mic' ? 'Đang thu mic.' : 'Đang gửi WAV.');
  return input;
}

function sendFrame(s, input, samples) {
  if (!input.frames) {
    send(s, 'audio.start', { turn_id: input.id }, input.mode);
    if (input.mode === 'mic') status('Mic đang nhận âm thanh. Bấm Chốt lượt mic khi nói xong.');
  }
  send(s, 'audio.append', { turn_id: input.id, chunk_index: input.frames, pcm_s16le_base64: encodeFrame(samples) });
  input.frames++;
  if (input.frames === maxFrames) finishInput(s, true);
}

async function mic() {
  const s = session;
  if (!s) return;
  if (s.input?.mode === 'mic') {
    try {
      if (finishInput(s, true)) status('Đang đợi kết quả nhận dạng.');
      else phase(s, 'ready', 'Chưa có khung audio từ mic.');
    } catch (error) { showError(s, error); }
    return;
  }
  if (s.phase !== 'ready') return;
  phase(s, 'waiting', 'Đang mở mic.');
  let stream;
  try {
    await s.audio.resume();
    s.worklet ||= s.audio.audioWorklet.addModule('./capture.js');
    await s.worklet;
    stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true } });
    if (!active(s) || s.phase !== 'waiting') {
      stream.getTracks().forEach((track) => track.stop());
      return;
    }
    const source = s.audio.createMediaStreamSource(stream);
    const node = new AudioWorkletNode(s.audio, 'voice-qa-capture');
    const input = startInput(s, 'mic', { source, node, stream });
    node.port.onmessage = ({ data }) => {
      if (!active(s) || s.input !== input) return;
      try { sendFrame(s, input, data); } catch (error) { showError(s, error); }
    };
    source.connect(node);
    node.connect(s.audio.destination);
  } catch (error) {
    if (s.input?.stream === stream && stream) finishInput(s, false);
    else stream?.getTracks().forEach((track) => track.stop());
    phase(s, 'ready', 'Không mở được mic.');
    if (active(s)) status(error.message, true);
  }
}

async function wav() {
  const s = session;
  const file = fileInput.files[0];
  if (s?.phase !== 'ready' || !file) return;
  phase(s, 'waiting', 'Đang đọc WAV.');
  try {
    await s.audio.resume();
    if (file.size > 8 * 1024 * 1024) throw new Error('File vượt 8 MiB.');
    const audio = await s.audio.decodeAudioData(await file.arrayBuffer());
    if (audio.duration <= 0 || audio.duration > 25) throw new Error('Chọn WAV dài tối đa 25 giây.');
    if (!active(s)) return;
    const input = startInput(s, 'WAV');
    const frame = new Float32Array(FRAME_SAMPLES);
    const channels = Array.from({ length: audio.numberOfChannels }, (_, index) => audio.getChannelData(index));
    const frameCount = Math.ceil(audio.length / FRAME_SAMPLES) + 70;
    for (let i = 0; i < frameCount && active(s) && s.input === input; i++) {
      const offset = i * FRAME_SAMPLES;
      for (let sample = 0; sample < FRAME_SAMPLES; sample++) {
        frame[sample] = channels.reduce((sum, channel) => sum + (channel[offset + sample] || 0), 0) / channels.length;
      }
      sendFrame(s, input, frame);
      await delay(20);
    }
    if (active(s) && s.input === input) finishInput(s, true);
  } catch (error) {
    if (s.input) showError(s, error);
    else {
      phase(s, 'ready', 'Chưa gửi WAV.');
      if (active(s)) status(error.message, true);
    }
  }
}

async function submitTranscript(event) {
  event.preventDefault();
  const s = session;
  const text = transcriptInput.value.trim();
  if (!text || s?.phase !== 'ready') return;
  phase(s, 'waiting', 'Đang gửi transcript.');
  try {
    const { turn_id } = await api(s, './stage-transcript', 'POST', { call_session_id: s.id, transcript: text });
    if (!active(s)) return;
    const input = startInput(s, 'transcript', { id: turn_id });
    const frame = new Float32Array(FRAME_SAMPLES);
    for (let index = 0; index < 12; index++) sendFrame(s, input, frame);
    finishInput(s, true);
    transcriptInput.value = '';
    status('Đang đợi agent trả lời.');
  } catch (error) {
    finishInput(s, false);
    if (active(s)) {
      phase(s, 'ready', 'Chưa gửi được transcript.');
      status(error.message, true);
    }
  }
}

async function end() {
  const s = session;
  if (!s || s.closing) return;
  s.closing = true;
  controls();
  finishInput(s, false);
  stopPlayback(s);
  clearInterval(s.heartbeat);
  s.ws?.close();
  try {
    if (s.id) await api(s, '/api/v1/calls/' + s.id + '/end', 'POST', { reason: 'CUSTOMER_ENDED' });
    status('Cuộc gọi đã kết thúc.');
  } catch (error) {
    status(error.message, true);
  } finally {
    await s.audio?.close().catch(() => {});
    session = null;
    controls();
  }
}

$('start').onclick = start;
$('end').onclick = end;
if (transcriptForm) transcriptForm.onsubmit = submitTranscript;
else {
  $('mic').onclick = mic;
  $('send-wav').onclick = wav;
  fileInput.onchange = controls;
}
document.addEventListener('visibilitychange', () => {
  const s = session;
  if (document.hidden && s && (s.response || s.input)) {
    showError(s, new Error('Tab đã ẩn khi đang truyền audio. Hãy kết thúc cuộc gọi và thử lại.'));
  }
});
window.addEventListener('pagehide', () => {
  const s = session;
  if (!s) return;
  s.closing = true;
  finishInput(s, false);
  stopPlayback(s);
  clearInterval(s.heartbeat);
  s.ws?.close();
  void s.audio?.close();
  if (s.id) void fetch('/api/v1/calls/' + s.id + '/end', { method: 'POST', keepalive: true,
    headers: { Authorization: 'Bearer ' + s.token, 'Content-Type': 'application/json', 'Idempotency-Key': crypto.randomUUID() },
    body: JSON.stringify({ reason: 'CUSTOMER_ENDED' }) }).catch(() => {});
});
