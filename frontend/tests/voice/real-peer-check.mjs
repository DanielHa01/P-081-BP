import assert from 'node:assert/strict';
import { chromium } from 'playwright';

// The pytest harness supplies a disposable real API and voice server.
const launch = process.env.GSM_CHROME_EXECUTABLE
  ? { executablePath: process.env.GSM_CHROME_EXECUTABLE }
  : { channel: 'chrome' };
const browser = await chromium.launch(launch);
try {
  const page = await browser.newPage();
  page.setDefaultTimeout(15_000);
  await page.addInitScript((pauseRouteCapture) => {
    if (pauseRouteCapture) {
      const Worklet = window.AudioWorkletNode;
      window.AudioWorkletNode = class extends Worklet {
        constructor(context, name, options) {
          super(context, name, options);
          if (name === 'gsm08-pcm-capture') window.pauseFixtureCapture = () => { this.port.onmessage = null; };
        }
      };
    }
    let gain;
    navigator.mediaDevices.getUserMedia = async () => {
      const audio = new AudioContext();
      await audio.resume();
      const destination = audio.createMediaStreamDestination();
      gain = audio.createGain();
      gain.gain.value = 0;
      const oscillator = audio.createOscillator();
      oscillator.connect(gain).connect(destination);
      oscillator.start();
      window.fixtureMicTrack = destination.stream.getAudioTracks()[0];
      return destination.stream;
    };
    window.fixtureUtter = async () => {
      if (!gain) throw new Error('Missing audio capture');
      gain.gain.value = 0.3;
      await new Promise((resolve) => setTimeout(resolve, 280));
      gain.gain.value = 0;
    };
  }, process.env.GSM_TEST_VOICE_SCENARIO === 'route-timeout');
  const events = [];
  page.on('websocket', (ws) => {
    if (!ws.url().endsWith('/api/v1/voice-stream')) return;
    const observe = ({ payload }) => events.push(JSON.parse(payload));
    ws.on('framesent', observe);
    ws.on('framereceived', observe);
  });
  const received = (type) => events.filter((event) => event.type === type);
  async function until(type, count) {
    const deadline = Date.now() + 8_000;
    while (received(type).length < count && Date.now() < deadline) {
      await page.waitForTimeout(25);
    }
    assert.ok(received(type).length >= count, `Expected ${count} ${type}; saw ${events.map((event) => event.type).join(', ')}`);
    return received(type)[count - 1];
  }
  const speak = () => page.evaluate(() => window.fixtureUtter());
  const startsAfter = (count) => until('server.response.started', count);
  const drain = (count) => until('client.playback.finished', count);

  await page.goto(process.env.GSM_TEST_UI_ORIGIN + '/dev/login', { waitUntil: 'domcontentloaded', timeout: 30_000 });
  await page.getByLabel('Email').fill(process.env.GSM_TEST_LOGIN_EMAIL);
  await page.getByLabel('Mật khẩu').fill(process.env.GSM_TEST_LOGIN_PASSWORD);
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await page.getByRole('button', { name: 'Bắt đầu cuộc gọi', exact: true }).click();
  await page.getByRole('button', { name: 'Bật microphone', exact: true }).click();
  await until('client.audio.append', 4);

  const scenario = process.env.GSM_TEST_VOICE_SCENARIO;
  if (scenario === 'route-timeout') {
    await speak();
    await drain(1);
    await until('client.audio.start', 2);
    const starts = received('client.audio.start').length;
    await page.evaluate(() => window.pauseFixtureCapture());
    assert.equal((await until('server.error', 1)).payload.code, 'INPUT_TIMEOUT');
    await until('client.audio.start', starts + 1);
    const microphoneFeedback = page.locator('.voice-mic-feedback:visible');
    const responseFeedback = page.locator('.voice-reply-feedback:visible');
    await microphoneFeedback.waitFor();
    await speak();
    await responseFeedback.filter({ hasText: 'Đã nghe tiếng nói' }).waitFor();
    await responseFeedback.filter({ hasText: /Đang xử lý|Đã nhận/ }).waitFor();
    await page.getByRole('button', { name: 'Xe máy', exact: true }).waitFor();
    await microphoneFeedback.waitFor();
    await drain(2);
    await speak();
    await page.getByText('Nội dung bác đồng ý', { exact: true }).waitFor();
    await microphoneFeedback.waitFor();
    await drain(3);
    assert.equal(received('server.booking.updated').length, 0);
  } else if (scenario === 'happy-path' || scenario === 'final-tts-error') {
    const opening = await startsAfter(1);
    assert.equal((await drain(1)).payload.response_id, opening.payload.response_id);
    assert.equal(received('server.transcript.final').length, 0);
    for (const number of [2, 3, 4]) {
      await speak();
      const reply = await startsAfter(number);
      assert.equal((await drain(number)).payload.response_id, reply.payload.response_id);
      assert.equal(received('server.booking.updated').length, 0);
    }
    await speak();
    const booked = await until('server.booking.updated', 1);
    assert.equal(booked.payload.status, 'CONFIRMED');
    if (scenario === 'happy-path') {
      assert.equal((await drain(5)).payload.response_id, (await startsAfter(5)).payload.response_id);
    }
    await page.waitForURL(url => url.pathname === '/customer/trips' && url.searchParams.get('bookingId') === booked.payload.booking_id);
    await page.waitForFunction(() => window.fixtureMicTrack?.readyState === 'ended');
    if (scenario === 'final-tts-error') assert.equal(received('client.playback.finished').length, 4);
    const bookingCode = page.getByText(booked.payload.booking_code, { exact: true }).first();
    await bookingCode.waitFor();
    assert.equal(received('client.audio.commit').length, 0);
    assert.equal(received('server.audio.cancelled').length, 0);
    console.log(await bookingCode.innerText());
  } else if (scenario.endsWith('screen-consent')) {
    await speak();
    await drain(1);
    await page.getByText('Mời bác trả lời xác nhận', { exact: true }).first().waitFor();
    await speak();
    await drain(2);
    await page.getByRole('button', { name: 'Xe máy', exact: true }).click();
    const motorbike = page.locator('label.service-tier-row').filter({ has: page.getByRole('radio', { name: /Xe máy/i }) });
    await motorbike.click();
    assert.ok(await motorbike.getByRole('radio').isChecked());
    await page.getByRole('button', { name: /^Tiếp tục/ }).click();
    const summary = await startsAfter(3);
    await page.getByText('Nội dung bác đồng ý', { exact: true }).waitFor();
    if (scenario === 'legacy-screen-consent') await page.getByText(/VND \(PROJECT_DEMO\)/).waitFor();
    assert.equal((await drain(3)).payload.response_id, summary.payload.response_id);
    await page.locator('.consent-footer').getByText('Mời bác trả lời xác nhận', { exact: true }).waitFor();
    assert.equal(await page.getByRole('button', { name: 'Gửi lượt nói', exact: true }).count(), 0);
    assert.equal(received('server.transcript.final').length, 2);
    assert.equal(received('server.booking.updated').length, 0);
    await speak();
    const booked = await until('server.booking.updated', 1);
    assert.equal(booked.payload.status, 'CONFIRMED');
    assert.equal((await drain(4)).payload.response_id, (await startsAfter(4)).payload.response_id);
    const bookingCode = page.getByText(booked.payload.booking_code, { exact: true }).first();
    await bookingCode.waitFor();
    assert.equal(received('server.response.started').length, 4);
    assert.equal(received('client.audio.commit').length, 0);
    assert.equal(received('server.audio.cancelled').length, 0);
    console.log(await bookingCode.innerText());
  } else {
    const interrupt = page.getByRole('button', { name: 'Ngắt phản hồi', exact: true });
    const callControls = page.getByRole('button', { name: 'Cuộc gọi', exact: true });
    async function interruptSummary(summary, number) {
      if (!(await interrupt.isVisible()) && await callControls.getAttribute('aria-expanded') !== 'true') {
        await callControls.click();
      }
      await interrupt.click();
      assert.equal((await until('client.interrupt', number)).payload.response_id, summary.payload.response_id);
      const cancelled = await until('server.audio.cancelled', number);
      assert.equal(cancelled.payload.response_id, summary.payload.response_id);
      assert.equal(cancelled.payload.reason, 'BARGE_IN');
    }

    await speak();
    await drain(1);
    await speak();
    await drain(2);
    await speak();
    const firstSummary = await startsAfter(3);
    await interruptSummary(firstSummary, 1);
    await speak();
    const repeatedSummary = await startsAfter(4);
    assert.equal(received('server.booking.updated').length, 0);
    await interruptSummary(repeatedSummary, 2);
    await speak();
    await drain(3);
    await speak();
    await drain(4);
    await speak();
    await drain(5);
    await speak();
    const booked = await until('server.booking.updated', 1);
    assert.equal(booked.payload.status, 'CONFIRMED');
    await drain(6);
    const bookingCode = page.getByText(booked.payload.booking_code, { exact: true }).first();
    await bookingCode.waitFor();
    assert.equal(received('client.audio.commit').length, 0);
    const acknowledgedIds = received('client.playback.finished').map((event) => event.payload.response_id);
    assert.ok(!acknowledgedIds.includes(firstSummary.payload.response_id));
    assert.ok(!acknowledgedIds.includes(repeatedSummary.payload.response_id));
    console.log(await bookingCode.innerText());
  }
} finally {
  await browser.close();
}
