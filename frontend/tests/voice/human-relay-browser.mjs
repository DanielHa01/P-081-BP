import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { chromium } from '@playwright/test';
import { createServer } from 'vite';

let input = '';
for await (const chunk of process.stdin) input += chunk;
const config = JSON.parse(input);
const vite = await createServer({
  server: {
    host: '127.0.0.1',
    port: Number(new URL(config.origin).port),
    strictPort: true,
    proxy: { '/api/v1/voice-stream': { target: config.api, ws: true } },
  },
  plugins: [{
    name: 'relay-qa-page',
    configureServer(server) {
      server.middlewares.use('/relay-qa', (_req, res) => {
        res.setHeader('Content-Type', 'text/html');
        res.end('<!doctype html><title>Duplex QA</title>');
      });
    },
  }],
  logLevel: 'error',
});
const frontendSockets = new Set();
vite.httpServer?.on('connection', socket => {
  frontendSockets.add(socket);
  socket.once('close', () => frontendSockets.delete(socket));
});
await vite.listen();
let browser;
try {
  browser = await chromium.launch({
    executablePath: process.env.GSM_CHROME_EXECUTABLE,
    args: ['--no-proxy-server', '--autoplay-policy=no-user-gesture-required', '--disable-background-timer-throttling',
      '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows'],
  });
  async function prepare(role, frequency, ticket) {
    const context = await browser.newContext();
    const page = await context.newPage();
    await page.goto(config.origin + '/relay-qa');
    await page.evaluate(async ({ role, frequency, ticket, callId, voiceOrigin }) => {
      const { WebSocketVoiceTransport } = await import('/src/modules/voice/transport/WebSocketVoiceTransport.ts');
      const microphone = new AudioContext({ sampleRate: 16000 });
      const oscillator = microphone.createOscillator();
      const destination = microphone.createMediaStreamDestination();
      oscillator.frequency.value = frequency;
      oscillator.connect(destination);
      oscillator.start();
      await microphone.resume();
      navigator.mediaDevices.getUserMedia = async () => destination.stream;

      const result = window.relayResult = { local: 0, remote: 0, frames: [], errors: [], wire: {} };
      window.WebSocket = class extends WebSocket {
        constructor(...args) {
          super(...args);
          this.addEventListener('message', event => {
            const kind = JSON.parse(event.data).type;
            result.wire[kind] = (result.wire[kind] ?? 0) + 1;
          });
          this.addEventListener('close', event => {
            result.wire.close = event.code;
          });
        }
      };
      const start = AudioBufferSourceNode.prototype.start;
      AudioBufferSourceNode.prototype.start = function (...args) {
        const output = this.buffer?.getChannelData(0);
        if (output?.length === 320) {
          let crossings = 0;
          let energy = 0;
          for (let index = 1; index < output.length; index++) {
            if (output[index - 1] < 0 && output[index] >= 0) crossings++;
            energy += output[index] * output[index];
          }
          result.frames.push({ crossings, energy, scheduledAt: args[0] });
        }
        return start.apply(this, args);
      };

      const transport = new WebSocketVoiceTransport({
        origin: voiceOrigin,
        role,
        requireHumanController: true,
        issueTicket: async () => ticket,
        getCall: async () => ({ call_session_id: callId, status: 'HUMAN_ACTIVE' }),
        listEvents: async (_callId, after) => ({ events: [], next_after_seq: after }),
        onMicLevel: level => { result.local = Math.max(level, result.local); },
        onRemoteLevel: level => { result.remote = Math.max(level, result.remote); },
      });
      transport.onEvent(event => {
        if (event.type === 'session.error') result.errors.push(event.message);
      });
      await transport.connect({ callId });
      window.stopRelayQA = () => {
        transport.disconnect();
        oscillator.stop();
        void microphone.close();
      };
    }, { role, frequency, ticket, callId: config.call, voiceOrigin: config.voiceOrigin });
    return page;
  }

  const customer = await prepare('CUSTOMER', 400, config.customerTicket);
  const operator = await prepare('OPERATOR', 800, config.operatorTicket);
  try {
    await Promise.all([customer, operator].map(page => page.waitForFunction(
      () => window.relayResult.frames.length >= 75 && window.relayResult.remote > 0.05,
      undefined, { timeout: 15_000 },
    )));
  } catch (error) {
    console.error(await Promise.all([customer, operator].map(page => page.evaluate(() => ({
      local: window.relayResult.local, remote: window.relayResult.remote, frames: window.relayResult.frames.length,
      errors: window.relayResult.errors, wire: window.relayResult.wire, visible: !document.hidden,
    })))));
    throw error;
  }


  async function verify(page, expectedCrossings) {
    const result = await page.evaluate(() => window.relayResult);
    assert.deepEqual(result.errors, []);
    assert.ok(result.local > 0.05 && result.remote > 0.05);
    const audible = result.frames.filter(frame => frame.energy > 1);
    assert.ok(audible.length >= 65, 'PCM must reach the receiver playback node continuously for >1 s');
    const matching = audible.filter(frame => Math.abs(frame.crossings - expectedCrossings) <= 1);
    assert.ok(matching.length / audible.length > 0.95, 'Playback must contain the opposite mic signal');
    assert.ok(audible.at(-1).scheduledAt - audible[0].scheduledAt >= 1.25);
  }
  await Promise.all([verify(customer, 16), verify(operator, 8)]);

  const resolve = await fetch(config.api + '/api/v1/operator/handoffs/' + config.handoff + '/resolve', {
    method: 'POST',
    headers: { ...config.operatorAuth, 'Content-Type': 'application/json', 'Idempotency-Key': randomUUID() },
    body: JSON.stringify({ outcome: 'END_CALL', resolution_note: '' }),
  });
  assert.ok(resolve.ok, 'Resolve returned HTTP ' + resolve.status);
  // Allow the receiver to handle socket closure before checking the output has stopped.
  await customer.waitForTimeout(200);
  const readCounts = () => Promise.all([customer, operator].map(
    page => page.evaluate(() => window.relayResult.frames.length),
  ));
  const stopped = await readCounts();
  await customer.waitForTimeout(750);
  assert.deepEqual(await readCounts(), stopped, 'Resolve must stop audio in both browsers');
  await Promise.all([customer, operator].map(page => page.evaluate(() => window.stopRelayQA())));
  console.log('Both Chromium receivers rendered >1 s of distinct peer PCM and stopped after resolve.');
} finally {
  await browser?.close();
  frontendSockets.forEach(socket => socket.destroy());
  await vite.close();
}
