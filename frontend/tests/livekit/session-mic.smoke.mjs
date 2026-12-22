// Run once against the isolated Task 2 services and the DEV frontend.
import assert from 'node:assert/strict';
import { execFileSync, spawn } from 'node:child_process';
import { createHmac, randomUUID } from 'node:crypto';
import { readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createInterface } from 'node:readline';
import { setTimeout as sleep } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';
import { chromium } from '@playwright/test';
import { armBrowserOutput, measureAoede, measureBargeIn, measureOutput, measureVietNote, sampleBaselineMedia } from './qa-audio-measure.mjs';
import { runNativeGraphSmoke } from './qa-native-dialogue.mjs';

const web = 'http://127.0.0.1:5173';
const api = 'http://127.0.0.1:18081';
const sfu = 'http://127.0.0.1:17880';
const probeContainer = 'gsm08-rtc-probe';
const bidirectional = process.argv.includes('--bidirectional');
const pipeline = process.argv.includes('--voice-pipeline');
const booking = process.argv.includes('--booking');
const twoAcks = process.argv.includes('--two-acks');
const baseline = process.argv.find((argument) => argument.startsWith('--audio-baseline='))?.split('=')[1];
const vietnote = baseline === 'vietnote';
const aoede = process.argv.includes('--aoede-tts');
const nativeGraph = process.argv.includes('--native-graph');
const vietnoteCase = process.argv.find((argument) => argument.startsWith('--vietnote-case='))?.split('=')[1];
const vietnoteGuard = ['noise', 'resume'].includes(vietnoteCase);
const endpointMatrix = vietnoteCase === 'endpoint-matrix';
const endpointMs = Number(process.env.GSM_RTC_VIETNOTE_ENDPOINT_MS ?? 500);
const barge = vietnote || ['barge', 'barge-resume'].includes(baseline);
const presentationScenario = booking || twoAcks;
const audioFile = join(tmpdir(), `gsm08-rtc-mic-${randomUUID()}.wav`);
let browser;
let receiver;
let pendingCall;
let nativeMediaVerified;
let cleanupStartedAt;
let stage = 'setup';

function participantToken(video, identity, kind) {
  const now = Math.floor(Date.now() / 1000);
  const b64 = (value) => Buffer.from(JSON.stringify(value)).toString('base64url');
  const encoded = b64({ alg: 'HS256', typ: 'JWT' }) + '.' + b64({
    iss: process.env.GSM_LIVEKIT_API_KEY, sub: identity, nbf: now, exp: now + 60, video, kind,
  });
  return encoded + '.' + createHmac('sha256', process.env.GSM_LIVEKIT_API_SECRET).update(encoded).digest('base64url');
}

function writeSyntheticMicrophone() {
  const rate = 48000;
  const samples = rate * 12;
  const wav = Buffer.alloc(44 + samples * 2);
  wav.write('RIFF', 0); wav.writeUInt32LE(wav.length - 8, 4); wav.write('WAVEfmt ', 8);
  wav.writeUInt32LE(16, 16); wav.writeUInt16LE(1, 20); wav.writeUInt16LE(1, 22);
  wav.writeUInt32LE(rate, 24); wav.writeUInt32LE(rate * 2, 28);
  wav.writeUInt16LE(2, 32); wav.writeUInt16LE(16, 34);
  wav.write('data', 36); wav.writeUInt32LE(samples * 2, 40);
  for (let i = 0; i < samples; i += 1) {
    wav.writeInt16LE(Math.round(8500 * Math.sin(2 * Math.PI * 660 * i / rate)), 44 + i * 2);
  }
  writeFileSync(audioFile, wav);
}

function ownerState(id) {
  assert.match(id, /^[a-f0-9-]{36}$/i);
  return execFileSync('docker', ['exec', 'gsm08-rtc-pg', 'psql', '-U', 'postgres', '-d', 'gsm08_rtc',
    '-Atc', `SELECT dispatch_state || ':' || active::text FROM call_voice_owners WHERE owner_id='${id}'::uuid`],
  { encoding: 'utf8' }).trim();
}

async function roomPresent(roomName) {
  const response = await fetch(sfu + '/twirp/livekit.RoomService/ListRooms', {
    method: 'POST', headers: { 'Content-Type': 'application/json',
      Authorization: 'Bearer ' + participantToken({ roomList: true }) },
    body: JSON.stringify({ names: [roomName] }),
  });
  assert.equal(response.status, 200);
  return ((await response.json()).rooms ?? []).some((room) => room.name === roomName);
}

async function probeHostClock(page, callId, token) {
  return page.evaluate(async ({ url, token }) => {
    const probes = [];
    const epoch = () => performance.timeOrigin + performance.now();
    for (let index = 0; index < 12; index += 1) {
      const before = epoch();
      const response = await fetch(url, { headers: { Authorization: 'Bearer ' + token } });
      if (!response.ok) throw new Error('Host clock probe failed');
      const serverTime = Date.parse(response.headers.get('X-GSM-Request-Time') ??
        (await response.json()).meta.server_time);
      const after = epoch();
      probes.push({ offsetMs: Math.round(serverTime - (before + after) / 2),
        halfRttMs: Math.ceil((after - before) / 2) });
    }
    return probes.sort((a, b) => a.halfRttMs - b.halfRttMs)[0];
  }, { url: api + '/api/v1/calls/' + callId, token });
}

try {
  assert.ok(process.env.GSM_LIVEKIT_API_KEY && process.env.GSM_LIVEKIT_API_SECRET);
  assert.ok(process.env.GSM_SEED_CUSTOMER_EMAIL && process.env.GSM_SEED_CUSTOMER_PASSWORD);
  if (barge) assert.ok(process.env.GSM_RTC_BARGE_WORKER_LOG);
  if (vietnote) assert.ok(process.env.GSM_LIVEKIT_VIETNOTE_TRACE);
  if (aoede) assert.ok(vietnote && !vietnoteCase);
  if (nativeGraph) assert.ok(vietnote && !aoede && !vietnoteCase && process.env.GSM_RTC_NATIVE_CDP &&
    process.env.GSM_RTC_NATIVE_MIC_FEEDER && process.env.GSM_RTC_BOOKING_FIXTURES);
  if (vietnoteCase) assert.ok(vietnote && ['endpoint', 'endpoint-matrix', 'noise', 'resume'].includes(vietnoteCase));
  if (endpointMatrix) assert.ok([200, 500].includes(endpointMs));
  if (presentationScenario) assert.ok(pipeline && process.env.GSM_RTC_BOOKING_FIXTURES && !(booking && twoAcks));
  else if (baseline) assert.ok((barge || ['legacy', 'native'].includes(baseline)) &&
    (nativeGraph || process.env.GSM_RTC_INPUT_WAV) && !pipeline && !bidirectional);
  else if (pipeline) assert.ok(process.env.GSM_RTC_INPUT_WAV);
  else writeSyntheticMicrophone();
  const probeSource = fileURLToPath(new URL('../../../scripts/gsm_integration/livekit_mic_probe.py', import.meta.url));
  execFileSync('docker', ['cp', probeSource, probeContainer + ':/tmp/gsm08-livekit-mic-probe.py'], { stdio: 'ignore' });
  const fixture = '/tmp/gsm08-qa-0-0.wav';
  if (bidirectional) {
    const source = fileURLToPath(new URL('../../../eval/voice/barge-in-study/qa-0-0.wav', import.meta.url));
    execFileSync('docker', ['cp', source, probeContainer + ':' + fixture], { stdio: 'ignore' });
  }
  browser = nativeGraph ? await chromium.connectOverCDP(process.env.GSM_RTC_NATIVE_CDP) : await chromium.launch({
    executablePath: process.env.GSM_RTC_CHROMIUM || undefined,
    args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream',
      ...(presentationScenario ? [] : [`--use-file-for-fake-audio-capture=${pipeline || baseline ? process.env.GSM_RTC_INPUT_WAV + '%noloop' : audioFile}`])],
  });
  const context = await browser.newContext({ permissions: ['microphone'] });
  await context.addInitScript(() => {
    const Base = window.RTCPeerConnection;
    window.qaPeerConnections = [];
    window.RTCPeerConnection = class extends Base {
      constructor(...args) { super(...args); window.qaPeerConnections.push(this); }
    };
  });
  if (presentationScenario || baseline) await context.addInitScript(({ useFixtureStream }) => {
    window.qaDataPackets = 0;
    const Peer = window.RTCPeerConnection;
    window.RTCPeerConnection = class extends Peer {
      constructor(...args) {
        super(...args);
        this.addEventListener('datachannel', ({ channel }) => {
          channel.addEventListener('message', () => { window.qaDataPackets += 1; });
        });
      }
      createDataChannel(...args) {
        const channel = super.createDataChannel(...args);
        channel.addEventListener('message', () => { window.qaDataPackets += 1; });
        return channel;
      }
    };
    let audio;
    let microphone;
    if (useFixtureStream) navigator.mediaDevices.getUserMedia = async () => {
      audio = new AudioContext();
      microphone = audio.createMediaStreamDestination();
      await audio.resume();
      return microphone.stream;
    };
    window.qaPlayFixture = async (encoded) => {
      const clip = await audio.decodeAudioData(Uint8Array.from(atob(encoded), (byte) => byte.charCodeAt(0)).buffer);
      const source = audio.createBufferSource();
      source.buffer = clip;
      source.connect(microphone);
      source.start(audio.currentTime + 0.75);
    };
    window.qaRendered = [];
    const start = AudioBufferSourceNode.prototype.start;
    AudioBufferSourceNode.prototype.start = function (...args) {
      if (this.context !== audio && this.buffer) {
        let peak = 0;
        for (const sample of this.buffer.getChannelData(0)) peak = Math.max(peak, Math.abs(sample));
        window.qaRendered.push({ peak, duration: this.buffer.duration, ended: false });
        const item = window.qaRendered.at(-1);
        this.addEventListener('ended', () => { item.ended = true; }, { once: true });
      }
      return start.apply(this, args);
    };
  }, { useFixtureStream: presentationScenario });
  const page = await context.newPage();
  page.setDefaultTimeout(18000);
  if (baseline) page.on('requestfailed', (request) => {
    const url = new URL(request.url());
    if (url.origin === api) {
      console.log(JSON.stringify({ event: 'api-request-failed', path: url.pathname, error: request.failure()?.errorText }));
    }
  });
  const unexpectedMediaEvents = [];
  if (twoAcks || baseline) {
    const diagnostics = (event, fields = {}) => {
      if (event === 'signal-close' || event === 'signal-leave' || event === 'alert' ||
          (event === 'signal-quality' && fields.local && fields.quality === 'LOST') || event === 'livekit-sdk') {
        unexpectedMediaEvents.push({ event, ...fields });
      }
      console.log(JSON.stringify({ event, at: Date.now(), ...fields }));
    };
    const { ConnectionQuality, DisconnectReason, SignalResponse } = await import('@livekit/protocol');
    page.on('websocket', (socket) => {
      if (new URL(socket.url()).port !== '17880') return;
      const quality = new Map();
      let localSid;
      socket.on('framereceived', ({ payload }) => {
        if (!Buffer.isBuffer(payload)) return;
        let message;
        try { ({ message } = SignalResponse.fromBinary(payload)); } catch { return; }
        if (message.case === 'join') {
          localSid = message.value.participant?.sid;
        } else if (message.case === 'connectionQuality') {
          for (const update of message.value.updates) {
            if (quality.get(update.participantSid) === update.quality) continue;
            quality.set(update.participantSid, update.quality);
            diagnostics('signal-quality', { local: update.participantSid === localSid, quality: ConnectionQuality[update.quality] });
          }
        } else if (message.case === 'leave') {
          diagnostics('signal-leave', { reason: DisconnectReason[message.value.reason], action: message.value.action });
        }
      });
    });
    page.on('framenavigated', (frame) => {
      if (frame === page.mainFrame()) diagnostics('navigation', { path: new URL(frame.url()).pathname });
    });
    page.on('pageerror', (error) => diagnostics('pageerror', { name: error.name }));
    page.on('console', (message) => {
      const signal = message.text().match(/ping timeout triggered|signal disconnected|connection quality lost|publisher disconnected|subscriber disconnected|could not recover connection|connection state mismatch|client leave request received|server leave|error reading from signal stream|websocket connection closed|pc disconnected/i);
      if (signal) diagnostics('livekit-sdk', { signal: signal[0] });
    });
    page.on('response', (response) => {
      const endpoint = new URL(response.url()).pathname.split('/').at(-1);
      if (endpoint === 'heartbeat' || endpoint === 'playback-finished' || response.request().method() === 'DELETE') {
        diagnostics('http', { method: response.request().method(), endpoint: response.request().method() === 'DELETE' ? 'release' : endpoint,
          status: response.status() });
      }
    });
    await page.exposeFunction('qaPlaybackDiagnostic', diagnostics);
    await context.addInitScript(() => {
      const Socket = window.WebSocket;
      window.WebSocket = class extends Socket {
        constructor(url, ...rest) {
          super(url, ...rest);
          if (new URL(url).port === '17880') {
            this.addEventListener('close', ({ code, wasClean }) => {
              void window.qaPlaybackDiagnostic('signal-close', { code, wasClean });
            });
          }
        }
      };
      const Audio = window.AudioContext;
      const Peer = window.RTCPeerConnection;
      window.RTCPeerConnection = class extends Peer {
        constructor(...args) {
          super(...args);
          const report = () => void window.qaPlaybackDiagnostic('peer', {
            connection: this.connectionState, ice: this.iceConnectionState, signaling: this.signalingState,
          });
          this.addEventListener('connectionstatechange', report);
          this.addEventListener('iceconnectionstatechange', report);
        }
      };
      let id = 0;
      window.AudioContext = class extends Audio {
        constructor(...args) {
          super(...args);
          const contextId = ++id;
          this.addEventListener('statechange', () => {
            void window.qaPlaybackDiagnostic('audio-context', { contextId, state: this.state, currentTime: this.currentTime });
          });
        }
      };
      window.addEventListener('DOMContentLoaded', () => {
        let previous;
        new MutationObserver(() => {
          const alert = document.querySelector('[role="alert"]')?.textContent;
          if (alert && alert !== previous) void window.qaPlaybackDiagnostic('alert', { alert });
          previous = alert;
        }).observe(document.body, { subtree: true, childList: true, characterData: true });
      });
    });
  }

  stage = 'frontend login';
  await page.goto(web + '/dev/login', { waitUntil: 'domcontentloaded' });
  await page.getByLabel('Email', { exact: true }).fill(process.env.GSM_SEED_CUSTOMER_EMAIL);
  await page.getByLabel('Mật khẩu', { exact: true }).fill(process.env.GSM_SEED_CUSTOMER_PASSWORD);
  const loginResponse = page.waitForResponse((response) => response.url() === api + '/api/v1/auth/login' && response.request().method() === 'POST');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  const login = await loginResponse;
  assert.equal(login.status(), 200);
  const accessToken = (await login.json()).data.access_token;
  await page.waitForURL('**/customer/call');
  await page.evaluate((playoutDelay) => {
    history.pushState(null, '', playoutDelay ? '/dev/livekit?qaPlayoutDelay=10' : '/dev/livekit');
    dispatchEvent(new PopStateEvent('popstate'));
  }, barge && process.env.GSM_RTC_BARGE_PLAYOUT_MS === '10');
  await page.getByRole('heading', { name: 'LiveKit · QA media nội bộ' }).waitFor();
  console.log('Frontend login 200; authenticated QA route rendered');

  stage = 'browser room join';
  const joinedResponse = page.waitForResponse((response) => response.url().endsWith('/livekit/join') && response.request().method() === 'POST');
  await page.getByRole('button', { name: 'Mở cuộc gọi QA mới' }).click();
  const joined = await joinedResponse;
  assert.equal(joined.status(), 200);
  const session = (await joined.json()).data;
  pendingCall = { callId: session.call_session_id, sessionId: session.session_id, accessToken };
  assert.equal(session.server_url, 'ws://127.0.0.1:17880');
  assert.equal(ownerState(session.session_id), 'READY:true');
  const mic = page.getByRole('button', { name: 'Bật mic QA' });
  await page.waitForFunction(() => document.body.textContent.includes('Trạng thái: ready'));
  console.log('Backend join 200; browser joined the assigned room and verified its identity');

  if (nativeGraph) {
    stage = 'native graph booking offer';
    const hostClock = await probeHostClock(page, session.call_session_id, accessToken);
    const result = await runNativeGraphSmoke({ page, mic, session, api, accessToken, hostClock, probeHostClock }).catch((error) => {
      const location = error.stack?.match(/qa-native-dialogue\.mjs:(\d+):\d+/)?.[1];
      if (location) console.log(`Native graph smoke check failed at qa-native-dialogue.mjs:${location}`);
      throw error;
    });
    console.log(JSON.stringify(result));
    const eventsBeforeCleanup = unexpectedMediaEvents.slice();
    nativeMediaVerified = async () => {
      const deadline = Date.now() + 2500;
      let closed;
      do {
        const trace = readFileSync(process.env.GSM_LIVEKIT_VIETNOTE_TRACE, 'utf8').split('\n').slice(0, -1)
          .map((line) => JSON.parse(line)).filter(({ session_id }) => session_id === session.session_id);
        closed = trace.find(({ event }) => event === 'sdk_closed');
        if (!closed) await sleep(100);
      } while (!closed && Date.now() < deadline);
      assert.ok(closed && closed.epoch_ms >= cleanupStartedAt, 'Native AgentSession closed before browser release');
      assert.deepEqual(eventsBeforeCleanup, [], 'Unexpected media event before cleanup');
    };
  } else if (baseline) {
    stage = 'baseline ' + baseline + ' fixture and media';
    assert.equal(session.consent_enabled, baseline === 'legacy');
    const callId = session.call_session_id;
    assert.match(callId, /^[\da-f-]{36}$/i);
    let hostClock = barge ? await probeHostClock(page, callId, accessToken) : null;
    const acknowledgments = [];
    const readSessionTrace = () => readFileSync(process.env.GSM_LIVEKIT_VIETNOTE_TRACE, 'utf8').split('\n').slice(0, -1)
      .map((line) => JSON.parse(line)).filter(({ session_id }) => session_id === session.session_id);
    page.on('response', (response) => {
      if (response.request().method() === 'POST' && response.url().endsWith('/livekit/playback-finished')) {
        acknowledgments.push(response.status());
      }
    });
    if (vietnote) {
      // Do not start the fixed fixture clock while the on-demand FP32 job is warming.
      await page.locator('audio[data-livekit-qa-audio]').waitFor({ state: 'attached', timeout: 40000 });
    }
    await mic.click();
    await page.getByLabel('Cấu hình thu âm thực tế').waitFor();
    await armBrowserOutput(page, { sampleRtp: false, measureMic: barge });
    const playoutDelay = barge
      ? await page.locator('audio[data-livekit-qa-audio]').getAttribute('data-livekit-qa-playout-delay') : null;
    if (barge) assert.equal(playoutDelay, process.env.GSM_RTC_BARGE_PLAYOUT_MS === '10' ? '0.01' : null,
      'Wrong LiveKit receiver playout hint');
    const started = Date.now();
    let sample;
    let activeMicSamples = 0;
    let samples = 0;
    let playbackReached = false;
    let aoedePlayoutCompleted = false;
    const observationMs = endpointMatrix ? 72000 : vietnoteGuard ? 18000 : vietnote ? 38000 : barge ? 32000 : 96000;
    while (Date.now() - started < observationMs) {
      sample = await sampleBaselineMedia(page);
      samples += 1;
      const microphone = sample.peers.flatMap((peer) => peer.microphone);
      const activeMic = microphone.some((track) => track.enabled && !track.muted && track.state === 'live');
      if (activeMic) activeMicSamples += 1;
      const inbound = sample.peers.flatMap((peer) => peer.rtp).filter((rtp) => rtp.type === 'inbound-rtp');
      playbackReached ||= !barge && (baseline === 'legacy'
        ? sample.finiteAudio?.some((audio) => audio.ended && audio.duration >= 30 && audio.peak > 0.002)
        : sample.playback?.playing && sample.playback.decodedSeconds >= 30 &&
          sample.playback.nonSilentSeconds >= 2 &&
          inbound.some((rtp) => rtp.totalSamplesReceived >= 30 * 48000));
      console.log(JSON.stringify({ baseline, second: (Date.now() - started) / 1000, ...sample }));
      if (!activeMic || sample.alert || sample.playback?.attached === false ||
          sample.peers.some((peer) => peer.connection === 'failed' || peer.connection === 'closed')) break;
      if (aoede && (aoedePlayoutCompleted = readSessionTrace().some(({ event, label, epoch_ms }) =>
        event === 'tts_response_done' && label === 'reply-2' && Date.now() - epoch_ms >= 350))) break;
      await sleep(Math.max(0, started + samples * 1000 - Date.now()));
    }
    const bookings = execFileSync('docker', ['exec', 'gsm08-rtc-pg', 'psql', '-U', 'postgres', '-d', 'gsm08_rtc',
      '-Atc', `SELECT count(*) FROM bookings WHERE call_session_id='${callId}'`], { encoding: 'utf8' }).trim();
    const owner = ownerState(session.session_id);
    const roomActive = await roomPresent(session.room_name);
    const call = await fetch(api + '/api/v1/calls/' + callId, { headers: { Authorization: 'Bearer ' + accessToken } });
    const callActive = call.ok && (await call.json()).data.status === 'ACTIVE';
    const eventsBeforeCleanup = unexpectedMediaEvents.slice();
    if (barge) {
      const observation = await page.evaluate(() => ({
        micFrames: window.qaOutput.micFrames, agentFrames: window.qaOutput.agentFrames,
        ...window.qaOutput.clockError(),
      }));
      if (vietnote && Math.abs(hostClock.offsetMs) + hostClock.halfRttMs > 45) {
        const after = await probeHostClock(page, callId, accessToken);
        assert.ok(Math.abs(after.offsetMs - hostClock.offsetMs) <= after.halfRttMs + hostClock.halfRttMs + 2,
          'Clock probes before and after speech disagree');
        if (after.halfRttMs < hostClock.halfRttMs) hostClock = after;
      }
      observation.hostClock = hostClock;
      console.log(JSON.stringify(observation));
      nativeMediaVerified = async () => {
        assert.equal(activeMicSamples, samples);
        assert.deepEqual(eventsBeforeCleanup, []);
        assert.deepEqual(acknowledgments, []);
        assert.ok(owner === 'READY:true' && roomActive && callActive && sample.playback?.attached &&
          (aoede ? aoedePlayoutCompleted : samples >= observationMs / 1000 - 1));
        assert.ok(sample.peers.flatMap((peer) => peer.microphone).some(({ settings }) =>
          settings.echoCancellation && settings.noiseSuppression && settings.autoGainControl));
        const workerLog = readFileSync(process.env.GSM_RTC_BARGE_WORKER_LOG, 'utf8');
        const measureInteraction = () => measureBargeIn(observation, workerLog,
          baseline === 'barge-resume' || vietnoteCase === 'resume',
          process.env.GSM_RTC_BARGE_MIN_DURATION || undefined,
          vietnoteCase === 'noise' || process.env.GSM_RTC_BARGE_NOISE_CONTROL === '1',
          { expectNativePause: vietnote && !vietnoteCase, guardOnly: vietnoteGuard });
        const guardInteraction = vietnoteGuard ? measureInteraction() : null;
        if (guardInteraction) {
          console.log(JSON.stringify({ mode: baseline, scenario: vietnoteCase, sampleCount: 1, playoutDelay,
            ...guardInteraction }));
        }
        if (vietnote) {
          const deadline = Date.now() + 2500;
          let events = readSessionTrace();
          while (!events.some(({ event }) => event === 'sdk_closed') && Date.now() < deadline) {
            await sleep(100);
            events = readSessionTrace();
          }
          assert.ok(events.some(({ event }) => event === 'sdk_closed'), 'AgentSession did not close within the worker fence');
          if (aoede) {
            console.log(JSON.stringify(measureAoede(observation, events, workerLog)));
            assert.ok(events.find(({ event }) => event === 'sdk_closed').epoch_ms >= cleanupStartedAt,
              'AgentSession closed before browser cleanup');
          } else {
            measureVietNote(observation, events, workerLog, {
              guard: vietnoteCase, endpointOnly: vietnoteCase === 'endpoint',
              endpointMatrix, endpointMs: endpointMatrix ? endpointMs : 500,
            });
          }
        }
        if (guardInteraction) {
          assert.ok(guardInteraction.stimulusObserved && guardInteraction.challengeFinished,
            'Missing stimulus or original response did not finish');
          if (guardInteraction.falseInterruption) {
            assert.ok(vietnoteCase === 'resume' && guardInteraction.recoveredClip,
              'False interruption did not recover through native playback');
          }
        } else if (!aoede && vietnoteCase !== 'endpoint' && !endpointMatrix) {
          console.log(JSON.stringify({ mode: baseline, scenario: vietnoteCase, sampleCount: 1, playoutDelay,
            ...measureInteraction() }));
        }
      };
    }
    console.log(JSON.stringify({ baseline, callId, samples, activeMicSamples, ...(!barge && { playbackReached }), acknowledgments,
      owner, roomActive, callActive, bookings: Number(bookings), unexpectedMediaEvents }));
    assert.equal(bookings, '0');
    // A is the control arm. Record an adverse result without skipping cleanup or the B test.
    if (baseline === 'native') {
      nativeMediaVerified = () => {
        assert.ok(playbackReached, 'Browser did not receive 30 seconds of native RTP audio');
        assert.equal(activeMicSamples, samples);
        assert.deepEqual(acknowledgments, []);
        assert.deepEqual(eventsBeforeCleanup, []);
        assert.ok(owner === 'READY:true' && roomActive && callActive && sample.playback?.attached && samples >= 95);
      };
    }
  } else if (presentationScenario) {
    assert.equal(session.consent_enabled, true);
    const callId = session.call_session_id;
    assert.match(callId, /^[a-f0-9-]{36}$/i);
    const privateView = await fetch(api + '/local-voice-inspector');
    const cookie = privateView.headers.get('set-cookie').split(';')[0];
    const headers = { Authorization: 'Bearer ' + accessToken };
    const get = async (path) => {
      const response = await fetch(api + '/api/v1/' + path, { headers });
      assert.equal(response.status, 200);
      return (await response.json()).data;
    };
    const sql = (query) => execFileSync('docker', ['exec', 'gsm08-rtc-pg', 'psql', '-U', 'postgres',
      '-d', 'gsm08_rtc', '-Atc', query], { encoding: 'utf8' }).trim();
    const bookingCount = () => sql(`SELECT count(*) FROM bookings WHERE call_session_id='${callId}'`);
    const ackPath = api + '/api/v1/calls/' + callId + '/livekit/playback-finished';
    const acks = [];
    page.on('response', (response) => {
      if (response.url() === ackPath) acks.push({ status: response.status(), body: response.request().postDataJSON() });
    });
    await armBrowserOutput(page);
    await mic.click();
    await page.getByLabel('Cấu hình thu âm thực tế').waitFor();
    const target = { pickup: 'nhà hát lớn hà nội', dropoff: 'hồ hoàn kiếm' };
    const validPlace = (role, value) => value?.display_address?.toLocaleLowerCase('vi').includes(target[role]);
    let next = 'route';
    let offer;
    let done = false;
    for (let ordinal = 1; ordinal <= (twoAcks ? 2 : 8) && !done; ordinal += 1) {
      stage = 'booking turn ' + ordinal + ' (' + next + ')';
      const fixturePath = next === 'route' && process.env.GSM_RTC_BOOKING_ROUTE_WAV
        ? process.env.GSM_RTC_BOOKING_ROUTE_WAV : join(process.env.GSM_RTC_BOOKING_FIXTURES, next + '.wav');
      await page.evaluate((fixture) => window.qaPlayFixture(fixture), readFileSync(fixturePath).toString('base64'));
      const expires = Date.now() + 85000;
      let drained;
      let trace;
      do {
        assert.ok(Date.now() < expires, 'Response did not drain');
        const sample = await fetch(api + '/local-voice-inspector/state', { headers: { Cookie: cookie } });
        trace = (await sample.json()).rows.filter((row) => row.call_id === callId);
        const currentTurn = trace.find((row) => row.stage === 'voice.rtc.first_pcm' && row.ordinal === ordinal);
        assert.ok(!currentTurn || !trace.some((row) => row.turn_id === currentTurn.turn_id &&
          row.stage === 'voice.reply.suppressed'), 'VoiceHost suppressed the response');
        drained = trace.find((row) => row.stage === 'voice.rtc.output_drained' && row.ordinal === ordinal);
        if (!drained) await sleep(twoAcks ? 750 : 250);
      } while (!drained);
      const turn = trace.filter((row) => row.turn_id === drained.turn_id);
      const transcript = turn.find((row) => row.stage === 'voice.stt_detail')?.details.transcript;
      const reply = turn.find((row) => row.stage === 'voice.rtc_reply_detail')?.details.text;
      assert.ok(transcript && reply);
      assert.equal(turn.filter((row) => row.stage === 'voice.graph' && row.ok).length, 1);
      console.log(JSON.stringify({ ordinal, fixture: next, transcript, reply, frames: drained.frames }));
      const state = (await get('calls/' + callId)).state_snapshot;
      const text = reply.toLocaleLowerCase('vi');
      const vehicleMenu = state.route.confirmed && !state.current_confirmation_request_id && !!state.current_quote_id;
      const ack = async () => {
        stage = 'booking browser playback turn ' + ordinal;
        const matches = () => acks.find((value) => value.body.response_id === drained.response_id);
        const ackDeadline = Math.min(expires, Date.now() + drained.frames * 20 + 10000);
        while (!matches() && Date.now() < ackDeadline) await sleep(150);
        const result = matches();
        if (!result || result.status !== 200) {
          console.log(JSON.stringify(await page.evaluate(() => ({
            dataPackets: window.qaDataPackets, rendered: window.qaRendered,
            alert: document.querySelector('[role="alert"]')?.textContent,
          }))));
        }
        assert.equal(result?.status, 200);
        const rendered = await page.evaluate(() => window.qaRendered.at(-1));
        assert.ok(rendered?.ended && rendered.peak > 0.002);
        assert.equal(Math.round(rendered.duration * 50), drained.frames);
        console.log(JSON.stringify({ ordinal, ack: result.body, rendered }));
        return result.body;
      };
      if (next === 'book_explicit') {
        assert.ok(state.current_booking_id);
        const audio = await ack();
        const result = sql(`SELECT booking_code || '|' || dispatch_mode || '|' || status || '|' || fare_vnd
          FROM bookings WHERE call_session_id='${callId}'`);
        const [code, mode, status, fare] = result.split('|');
        assert.equal(bookingCount(), '1');
        assert.equal(mode, 'SIMULATED');
        assert.equal(status, 'CONFIRMED');
        assert.equal(Number(fare), offer.amount_vnd);
        const proof = sql(`SELECT count(*) FROM call_events p JOIN call_events f
          ON f.call_session_id=p.call_session_id AND f.seq>p.seq
          AND f.payload_redacted->>'presentation_event_id'=p.id::text
          WHERE p.call_session_id='${callId}' AND p.event_type='internal.presentation.completed'
          AND f.event_type='internal.customer.final' AND f.payload_redacted->>'decision'='CONFIRM'
          AND p.payload_redacted->>'response_id'='${offer.ack.response_id}'
          AND p.payload_redacted->>'confirmation_request_id'='${offer.ack.confirmation_request_id}'
          AND p.payload_redacted->>'rtc_session_id'='${session.session_id}'
          AND f.payload_redacted->>'rtc_session_id'='${session.session_id}'
          AND p.audio_epoch=f.audio_epoch AND p.context_revision=f.context_revision`);
        assert.equal(proof, '1');
        assert.ok(text.includes('đặt chuyến') || text.includes('mã chuyến'));
        console.log(JSON.stringify({ bookings: 1, code, mode, status, fare: Number(fare), proof, spokenResponse: audio.response_id }));
        done = true;
      } else {
        assert.equal(bookingCount(), '0');
        if (twoAcks && ordinal === 2) {
          for (const place of Object.values(target)) assert.ok(text.includes(place));
          assert.ok(text.includes('hai điểm này đúng không'));
          const body = await ack();
          assert.equal(body.confirmation_request_id, null);
          assert.equal(body.audio_epoch, session.audio_epoch);
          const proof = sql(`SELECT count(*) FROM call_events WHERE call_session_id='${callId}'
            AND event_type='internal.presentation.completed' AND payload_redacted->>'purpose'='ROUTE'
            AND payload_redacted->>'response_id'='${drained.response_id}'
            AND payload_redacted->>'rtc_session_id'='${session.session_id}'`);
          assert.equal(proof, '1');
          assert.equal((await get('calls/' + callId)).status, 'ACTIVE');
          assert.equal(ownerState(session.session_id), 'READY:true');
          await page.getByLabel('Cấu hình thu âm thực tế').waitFor();
          assert.ok(await roomPresent(session.room_name));
          assert.equal(acks.filter((value) => value.status === 200).length, 2);
          assert.equal(bookingCount(), '0');
          console.log(JSON.stringify({ acceptedAcks: 2, bookingCount: 0, owner: 'READY', call: 'ACTIVE', beforeExplicitCleanup: true }));
          done = true;
          continue;
        }
        if (twoAcks) assert.ok(text.includes('số 1, ' + target.pickup), 'Expected the same pickup-list response');
        if (state.current_confirmation_request_id) {
          const body = await ack();
          assert.equal(body.confirmation_request_id, state.current_confirmation_request_id);
          offer = await get('confirmation-requests/' + state.current_confirmation_request_id);
          assert.equal(offer.vehicle_category, 'MOTORBIKE');
          assert.equal(offer.status, 'PENDING');
          assert.ok(offer.amount_vnd > 0);
          for (const role of Object.keys(target)) assert.ok(validPlace(role, state.route[role]));
          const replay = await fetch(ackPath, { method: 'POST', headers: { ...headers, 'Content-Type': 'application/json' },
            body: JSON.stringify(body) });
          assert.equal(replay.status, 409);
          offer.ack = body;
          next = 'book_explicit';
        } else if (vehicleMenu) {
          const quote = await get('quotes/' + state.current_quote_id);
          assert.ok(quote.options.some((option) => option.vehicle_category === 'MOTORBIKE' && option.vehicle_ready));
          assert.ok(text.includes('xe máy'));
          await sleep(1000);
          next = 'motorbike';
        } else if (text.includes('hai điểm này đúng không') || text.includes('vị trí em đề xuất') || text.includes('số 1,')) {
          await ack();
          if (text.includes('hai điểm này đúng không')) {
            for (const place of Object.values(target)) assert.ok(text.includes(place));
            next = 'yes';
          } else if (text.includes('vị trí em đề xuất')) {
            assert.ok(Object.values(target).some((place) => text.includes(place)));
            next = 'choose';
          } else {
            assert.ok(Object.values(target).some((place) => text.includes('số 1, ' + place)));
            next = 'first';
          }
        } else {
          assert.ok(ordinal <= 2 && text.includes('mốc gần'), 'Unexpected clarification');
          await sleep(1000);
          next = 'route';
        }
      }
    }
    assert.ok(done, twoAcks ? 'Two playback ACKs required' : 'No booking after fixture conversation');
  } else if (pipeline) {
    const turnCount = process.argv.includes('--two-turns') ? 2 : 1;
    const callId = session.call_session_id;
    assert.match(callId, /^[a-f0-9-]{36}$/i);
    assert.equal(session.consent_enabled, false);
    const view = await fetch(api + '/local-voice-inspector');
    assert.equal(view.status, 200);
    const cookie = view.headers.get('set-cookie').split(';')[0];
    const turnIds = new Set();
    let previous;
    let trace = [];
    for (let ordinal = 1; ordinal <= turnCount; ordinal += 1) {
      stage = 'VoiceHost turn ' + ordinal + ' audio';
      await armBrowserOutput(page);
      if (ordinal === 1) await mic.click();
      await page.waitForFunction(() => {
        const output = window.qaOutput;
        return output?.firstPcmEpochMs && output.rtp?.packets > 0 &&
          !output.element.paused && !output.element.muted;
      }, undefined, { timeout: 75000 });
      stage = 'VoiceHost turn ' + ordinal + ' drain and state';
      const deadline = Date.now() + 35000;
      let drained;
      do {
        assert.ok(Date.now() < deadline, 'VoiceHost response did not drain');
        const sample = await fetch(api + '/local-voice-inspector/state', { headers: { Cookie: cookie } });
        trace = (await sample.json()).rows.filter((row) => row.call_id === callId);
        drained = trace.find((row) => row.stage === 'voice.rtc.output_drained' && row.ordinal === ordinal);
        if (!drained) await sleep(200);
      } while (!drained);

      assert.ok(!turnIds.has(drained.turn_id));
      turnIds.add(drained.turn_id);
      const turn = trace.filter((row) => row.turn_id === drained.turn_id);
      const exactlyOne = (name) => {
        const records = turn.filter((row) => row.stage === name);
        assert.equal(records.length, 1, name + ' did not occur once');
        return records[0];
      };
      const stt = exactlyOne('voice.stt_detail');
      const graph = exactlyOne('voice.graph');
      const reply = exactlyOne('voice.rtc_reply_detail');
      const firstChunk = exactlyOne('voice.first_chunk');
      const endpoint = exactlyOne('voice.endpoint.silence');
      const onset = exactlyOne('voice.input.started');
      assert.ok(stt.details.transcript && graph.ok && reply.details.text && drained.frames > 0);
      const evidence = await page.evaluate(async () => {
        const output = window.qaOutput;
        const measurements = { firstPcmEpochMs: output.firstPcmEpochMs, rtpPackets: output.rtp.packets,
          pcmPeakRms: Math.max(...output.envelope), audioSeconds: output.element.currentTime };
        await output.cleanup();
        return measurements;
      });
      assert.ok(evidence.firstPcmEpochMs >= firstChunk.at_unix_ms,
        'Browser PCM started before the current response; stale audio');
      const snapshot = await fetch(api + '/api/v1/calls/' + callId, {
        headers: { Authorization: 'Bearer ' + accessToken },
      });
      assert.equal(snapshot.status, 200);
      const state = (await snapshot.json()).data;
      assert.equal(state.status, 'ACTIVE');
      assert.equal(state.audio_epoch, session.audio_epoch);
      assert.equal(drained.audio_epoch, session.audio_epoch);
      assert.equal(state.context_revision, drained.revision);
      const route = state.state_snapshot.route;
      assert.equal(route.confirmed, false);
      const candidateIds =
        state.state_snapshot.candidate_sets.dropoff?.candidates?.map((candidate) => candidate.candidate_id) ?? [];
      const destination = { selected: route.dropoff, candidateIds };
      if (turnCount > 1) assert.ok(destination.selected || candidateIds.length > 0);
      if (previous) {
        assert.deepEqual(destination, previous.destination, 'Recall must retain the established destination');
        assert.ok(state.context_revision >= previous.revision);
      }
      previous = { destination, revision: state.context_revision };
      console.log(JSON.stringify({ ordinal, transcript: stt.details.transcript, reply: reply.details.text,
        epoch: state.audio_epoch, revision: state.context_revision, sentFrames: drained.frames,
        droppedBusyFrames: drained.dropped_frames, destinationCandidates: candidateIds.length,
        onsetToPcmMs: evidence.firstPcmEpochMs - onset.at_unix_ms,
        endpointToPcmMs: evidence.firstPcmEpochMs - endpoint.at_unix_ms,
        firstChunkToPcmMs: evidence.firstPcmEpochMs - firstChunk.at_unix_ms,
        sttMs: exactlyOne('voice.stt').elapsed_ms, graphMs: graph.elapsed_ms,
        ttsMs: turn.filter((row) => row.stage === 'voice.tts').reduce((sum, row) => sum + row.elapsed_ms, 0),
        ...evidence }));
      if (ordinal < turnCount) await sleep(1500);
    }
    await page.getByRole('button', { name: 'Tắt và nhả mic' }).click();
    stage = 'final turn counts and booking fence';
    const counts = execFileSync('docker', ['exec', 'gsm08-rtc-pg', 'psql', '-U', 'postgres', '-d', 'gsm08_rtc',
      '-Atc', `SELECT (SELECT count(*) FROM conversation_messages WHERE call_session_id='${callId}' AND channel='VOICE' AND speaker='CUSTOMER'),
      (SELECT count(*) FROM bookings WHERE call_session_id='${callId}'),
      (SELECT count(*) FROM confirmation_requests WHERE call_session_id='${callId}'),
      (SELECT count(*) FROM call_events WHERE call_session_id='${callId}' AND event_type IN ('internal.presentation.completed','internal.customer.final'))`],
    { encoding: 'utf8' }).trim();
    assert.equal(counts, turnCount + '|0|0|0');
    assert.equal(trace.filter((row) => row.stage === 'voice.graph').length, turnCount);
    assert.equal(trace.filter((row) => row.stage === 'voice.stt_detail').length, turnCount);
    assert.equal(trace.filter((row) => row.stage === 'voice.rtc.output_drained').length, turnCount);
    console.log(JSON.stringify({ finalTurns: turnCount, graphRuns: turnCount, bookings: 0, confirmations: 0, rtcConsent: false }));

  } else {
    stage = 'Python receiver and browser microphone';
    receiver = spawn('docker', ['exec', '-i', probeContainer, 'python', '/tmp/gsm08-livekit-mic-probe.py'],
      { stdio: ['pipe', 'pipe', 'ignore'], windowsHide: true });
    const lines = createInterface({ input: receiver.stdout })[Symbol.asyncIterator]();
    const nextLine = async () => {
      const line = await lines.next();
      assert.ok(!line.done, 'Probe exited before delivering the result');
      return JSON.parse(line.value);
    };
    const grant = {
      roomJoin: true, room: session.room_name, canSubscribe: true, canPublish: bidirectional,
      canPublishData: false, canUpdateOwnMetadata: false,
      ...(bidirectional ? { canPublishSources: ['microphone'] } : {}),
    };
    const probeSession = JSON.stringify({
      server_url: 'ws://livekit:7880', room_name: session.room_name, publisher_identity: session.participant_identity,
      token: participantToken(grant, bidirectional ? session.agent_identity : 'pcm-probe-' + randomUUID(),
        bidirectional ? 'agent' : undefined),
      ...(bidirectional ? { fixture, agent_identity: session.agent_identity } : {}),
    }) + '\n';
    if (bidirectional) receiver.stdin.write(probeSession);
    else receiver.stdin.end(probeSession);
    assert.equal((await nextLine()).ready, true);
    await mic.click();
    const settingsPanel = page.getByLabel('Cấu hình thu âm thực tế');
    await settingsPanel.waitFor();
    const capture = await settingsPanel.locator('dd').allTextContents();
    assert.deepEqual(capture.slice(0, 3), ['Bật', 'Bật', 'Bật']);
    const pcm = await nextLine();
    assert.ok(pcm.frames >= 50 && pcm.non_silent_frames >= 25 && (bidirectional || pcm.disconnected));
    assert.equal(pcm.sample_rate_hz, 48000);
    const iceHandle = await page.waitForFunction(async () => {
      for (const peer of window.qaPeerConnections) {
        const stats = await peer.getStats();
        const audio = [...stats.values()].find((entry) => entry.type === 'outbound-rtp' && entry.kind === 'audio' && entry.packetsSent > 0);
        const transport = audio && stats.get(audio.transportId);
        const pair = transport && stats.get(transport.selectedCandidatePairId);
        if (pair?.state !== 'succeeded' || !pair.nominated) continue;
        const local = stats.get(pair.localCandidateId);
        const remote = stats.get(pair.remoteCandidateId);
        return { state: pair.state, nominated: pair.nominated, local: local?.candidateType,
          remote: remote?.candidateType, protocol: remote?.protocol, audioPacketsSent: audio.packetsSent };
      }
      return false;
    });
    console.log(JSON.stringify({ chromium: browser.version(), capture, pcm, ice: await iceHandle.jsonValue() }));
    if (bidirectional) {
      stage = 'Vietnamese WAV output, decoding and browser playback';
      await measureOutput(page, receiver, nextLine);
      receiver.stdin.end('stop\n');
      assert.equal((await nextLine()).disconnected, true);
    }
  }

  stage = 'session cleanup';
  const release = !booking && !(baseline && ownerState(session.session_id) === 'CLOSED:false') && page.waitForResponse((response) =>
    response.url().endsWith(`/livekit/sessions/${session.session_id}`) && response.request().method() === 'DELETE');
  cleanupStartedAt = Date.now();
  await page.getByRole('button', { name: 'Kết thúc QA / hủy kết nối' }).click();
  if (release) assert.equal((await release).status(), 200);
  const deadline = Date.now() + 10000;
  while (ownerState(session.session_id) !== 'CLOSED:false' || await roomPresent(session.room_name)) {
    assert.ok(Date.now() < deadline, 'RTC room or owner did not clean up');
    await sleep(250);
  }
  await page.getByLabel('Cấu hình thu âm thực tế').waitFor({ state: 'hidden' });
  assert.equal(await page.locator('audio[data-livekit-qa-audio]').count(), 0);
  if (baseline) assert.equal(await page.evaluate(() => window.qaPeerConnections
    .some((peer) => peer.getSenders().some((sender) => sender.track?.readyState === 'live'))), false);
  pendingCall = undefined;
  console.log('Local capture released, owner CLOSED, room absent');
  if (nativeMediaVerified) {
    stage = 'native media acceptance after cleanup';
  await nativeMediaVerified();
  }

  if (!baseline) {
  stage = 'existing WebSocket';
  const wsReady = await page.evaluate(async ({ apiBase, bearer, upgradeOnly }) => {
    const headers = { Authorization: 'Bearer ' + bearer, 'Content-Type': 'application/json' };
    async function post(path, body, status) {
      const result = await fetch(apiBase + '/api/v1' + path, {
        method: 'POST', headers: { ...headers, 'Idempotency-Key': crypto.randomUUID() },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
      if (result.status !== status) throw new Error('WS HTTP status ' + result.status);
      return (await result.json()).data;
    }
    const call = await post('/calls', { voice_mode: 'LIVE', locale: 'vi-VN' }, 201);
    const path = '/calls/' + call.call_session_id;
    const ticket = await post(path + '/stream-tickets', undefined, 200);
    try {
      return await new Promise((resolve, reject) => {
        const socket = new WebSocket(ticket.websocket_url);
        const timer = setTimeout(() => { socket.close(); reject(new Error('WS ready timeout')); }, 6000);
        socket.onopen = () => {
          if (upgradeOnly) {
            clearTimeout(timer);
            resolve(true);
            socket.close();
            return;
          }
          socket.send(JSON.stringify({
            version: '1.0', type: 'client.session.start', event_id: crypto.randomUUID(), call_session_id: call.call_session_id,
            payload: { ticket: ticket.ticket, resume_after_seq: ticket.resume_after_seq },
          }));
        };
        socket.onmessage = (message) => {
          clearTimeout(timer);
          resolve(JSON.parse(message.data).type === 'server.session.ready');
          socket.close();
        };
        socket.onerror = () => { clearTimeout(timer); reject(new Error('WS connect failed')); };
      });
    } finally {
      await post(path + '/end', { reason: 'CUSTOMER_ENDED' }, 200);
    }
  }, { apiBase: api, bearer: accessToken, upgradeOnly: pipeline });
  assert.equal(wsReady, true);
  console.log(pipeline ? 'Existing WebSocket issued an authenticated ticket and upgraded without sending media'
    : 'Existing WebSocket received server.session.ready on a separate call');
  }
} catch (error) {
  // No URLs, tokens, Playwright request dumps or browser logs in smoke output.
  const line = error.stack?.match(/session-mic\.smoke\.mjs:(\d+):\d+/)?.[1];
  console.error(`Smoke failed at ${stage} (${error.name}${line ? ', line ' + line : ''})`);
  process.exitCode = 1;
} finally {
  await browser?.close();
  receiver?.kill();
  if (pendingCall) {
    const { callId, sessionId, accessToken } = pendingCall;
    const path = api + '/api/v1/calls/' + callId;
    const headers = { Authorization: 'Bearer ' + accessToken, 'Content-Type': 'application/json' };
    try {
      await fetch(path + '/livekit/sessions/' + sessionId, {
        method: 'DELETE', headers, signal: AbortSignal.timeout(5000),
      });
      const ended = await fetch(path + '/end', {
        method: 'POST', headers: { ...headers, 'Idempotency-Key': randomUUID() },
        body: JSON.stringify({ reason: 'CUSTOMER_ENDED' }), signal: AbortSignal.timeout(5000),
      });
      assert.equal(ended.status, 200);
    } catch {
      console.error('Unable to verify cleanup of the failed local QA call');
    }
  }
  rmSync(audioFile, { force: true });
}
