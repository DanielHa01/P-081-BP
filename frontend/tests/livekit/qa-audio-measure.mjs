import assert from 'node:assert/strict';
import { setTimeout as sleep } from 'node:timers/promises';

async function sampleClock(probe) {
  const before = Date.now();
  const remote = await probe();
  const after = Date.now();
  return { offset: remote - (before + after) / 2, halfRtt: (after - before) / 2 };
}

function compareEnvelope(source, decoded) {
  const normalize = (value) => Math.log1p(value * 100);
  const expected = source.map(normalize);
  const observed = decoded.map(normalize);
  const mean = (values) => values.reduce((a, b) => a + b, 0) / values.length;
  const centered = expected.map((value) => value - mean(expected));
  let best = { correlation: -1, index: 0 };
  for (let index = 0; index + expected.length <= observed.length; index += 1) {
    const segment = observed.slice(index, index + expected.length);
    const average = mean(segment);
    const cov = centered.reduce((sum, value, i) => sum + value * (segment[i] - average), 0);
    const norm = Math.sqrt(centered.reduce((sum, value) => sum + value * value, 0) *
      segment.reduce((sum, value) => sum + (value - average) ** 2, 0));
    if (norm && cov / norm > best.correlation) best = { correlation: cov / norm, index };
  }
  let consecutiveMissing = 0;
  let longestMissing = 0;
  source.forEach((value, i) => {
    consecutiveMissing = value > 0.02 && decoded[best.index + i] < 0.002 ? consecutiveMissing + 1 : 0;
    longestMissing = Math.max(longestMissing, consecutiveMissing);
  });
  return { correlation: best.correlation, longestMissingMs: longestMissing * 20 };
}

export async function armBrowserOutput(page, { sampleRtp = true, measureMic = false } = {}) {
  await page.locator('audio[data-livekit-qa-audio]').waitFor({ state: 'attached' });
  await page.getByRole('button', { name: 'Bật loa QA' }).click();
  await page.evaluate(async ({ sampleRtp, measureMic }) => {
    const element = document.querySelector('audio[data-livekit-qa-audio]');
    const context = new AudioContext({ sampleRate: 48000 });
    const input = context.createMediaStreamSource(element.srcObject);
    const module = URL.createObjectURL(new Blob([`
      class QAPcmMeter extends AudioWorkletProcessor {
        sum = 0; count = 0;
        process(inputs) {
          for (const value of inputs[0]?.[0] ?? []) {
            this.sum += value * value;
            if (++this.count === 960) {
              this.port.postMessage({ rms: Math.sqrt(this.sum / this.count), frame: currentFrame });
              this.sum = 0; this.count = 0;
            }
          }
          return true;
        }
      }
      registerProcessor('qa-pcm-meter', QAPcmMeter);
    `], { type: 'text/javascript' }));
    try { await context.audioWorklet.addModule(module); } finally { URL.revokeObjectURL(module); }
    const meter = new AudioWorkletNode(context, 'qa-pcm-meter');
    // Monitor the decoded track with a silent worklet output. The audio element
    // remains the only audible sink.
    input.connect(meter).connect(context.destination);
    const state = { context, input, meter, element, envelope: [], running: true };
    window.qaOutput = state;
    const now = () => performance.timeOrigin + performance.now();
    const playing = () => { state.playingEpochMs ??= now(); };
    element.addEventListener('playing', playing);
    state.cleanup = async () => {
      state.running = false;
      element.removeEventListener('playing', playing);
      input.disconnect();
      meter.disconnect();
      await context.close();
    };
    const clockOrigin = () => now() - context.currentTime * 1000;
    let origin = clockOrigin();
    const observation = ({ rms, frame }) => {
      const frameTime = frame * 1000 / context.sampleRate;
      const stamp = context.getOutputTimestamp();
      const outputOrigin = stamp.performanceTime > 0
        ? performance.timeOrigin + stamp.performanceTime - stamp.contextTime * 1000 : null;
      return [Math.round(clockOrigin() + frameTime), +rms.toFixed(5), Math.round(frameTime),
        outputOrigin === null ? null : Math.round(outputOrigin + frameTime)];
    };
    meter.port.onmessage = ({ data }) => {
      state.envelope.push(data.rms);
      if (measureMic) state.agentFrames.push(observation(data));
      if (data.rms > 0.002) state.firstPcmEpochMs ??= now();
    };
    if (measureMic) {
      const track = window.qaPeerConnections.flatMap((peer) => peer.getSenders())
        .map((sender) => sender.track).find((item) => item?.kind === 'audio');
      const mic = context.createMediaStreamSource(new MediaStream([track]));
      const micMeter = new AudioWorkletNode(context, 'qa-pcm-meter');
      state.agentFrames = [];
      state.micFrames = [];
      micMeter.port.onmessage = ({ data }) => { state.micFrames.push(observation(data)); };
      mic.connect(micMeter).connect(context.destination);
    }
    await context.resume();
    origin = clockOrigin();
    if (measureMic) state.clockError = () => ({
      audioClockDriftMs: +(clockOrigin() - origin).toFixed(2),
      wallClockOffsetMs: +(Date.now() - now()).toFixed(2),
    });
    if (!element.paused && element.readyState >= 2) playing();
    async function sample() {
      for (const peer of window.qaPeerConnections) {
        const report = await peer.getStats();
        for (const row of report.values()) {
          if (row.type !== 'inbound-rtp' || row.kind !== 'audio' || !row.packetsReceived) continue;
          state.firstRtpEpochMs ??= now();
          state.rtp = { packets: row.packetsReceived, lost: row.packetsLost,
            concealedSamples: row.concealedSamples, totalSamples: row.totalSamplesReceived,
            emittedSamples: row.jitterBufferEmittedCount };
        }
      }
      if (state.running) setTimeout(() => { void sample(); }, 10);
    }
    if (sampleRtp) void sample();
  }, { sampleRtp, measureMic });
}

export async function sampleBaselineMedia(page) {
  return page.evaluate(async () => {
    const fields = ['packetsSent', 'packetsReceived', 'packetsLost', 'bytesSent', 'bytesReceived', 'jitter',
      'fractionLost', 'roundTripTime', 'totalRoundTripTime', 'roundTripTimeMeasurements', 'reportsSent',
      'reportsReceived', 'totalSamplesReceived', 'concealedSamples', 'jitterBufferEmittedCount', 'jitterBufferDelay',
      'jitterBufferTargetDelay', 'jitterBufferMinimumDelay',
      'currentRoundTripTime', 'requestsSent', 'responsesReceived', 'nackCount'];
    const peers = await Promise.all(window.qaPeerConnections.map(async (pc) => {
      const report = await pc.getStats();
      const rtp = Array.from(report.values()).filter((stat) => stat.type.endsWith('rtp') && stat.kind === 'audio')
        .map((stat) => ({
          id: stat.id, type: stat.type, trackIdentifier: stat.trackIdentifier,
          ...Object.fromEntries(fields.filter((field) => Number.isFinite(stat[field])).map((field) => [field, stat[field]])),
        }));
      const ice = Array.from(report.values()).filter((stat) => stat.type === 'transport' && stat.selectedCandidatePairId)
        .map((stat) => {
          const pair = report.get(stat.selectedCandidatePairId);
          const local = pair && report.get(pair.localCandidateId);
          const remote = pair && report.get(pair.remoteCandidateId);
          return { id: pair?.id, protocol: local?.protocol, localType: local?.candidateType,
            remoteType: remote?.candidateType, state: pair?.state, rtt: pair?.currentRoundTripTime,
            requests: pair?.requestsSent, responses: pair?.responsesReceived };
        });
      const microphone = pc.getSenders().map((sender) => sender.track).filter((track) => track?.kind === 'audio')
        .map((track) => {
          const { sampleRate, channelCount, echoCancellation, noiseSuppression, autoGainControl } = track.getSettings();
          return { enabled: track.enabled, muted: track.muted, state: track.readyState,
            settings: { sampleRate, channelCount, echoCancellation, noiseSuppression, autoGainControl } };
        });
      return { connection: pc.connectionState, iceState: pc.iceConnectionState, microphone, rtp, ice };
    }));
    const output = window.qaOutput;
    const envelope = output?.envelope ?? [];
    return { peers, playback: output ? { attached: output.element.isConnected, decodedSeconds: envelope.length * 0.02,
      nonSilentSeconds: envelope.filter((rms) => rms > 0.002).length * 0.02,
      playing: !output.element.paused && !output.element.muted && output.element.readyState >= 2 } : null,
    finiteAudio: window.qaRendered, alert: document.querySelector('[role="alert"]')?.textContent };
  });
}

export function measureBargeIn(observation, workerLog, resume, expectedMinDuration, noiseControl = false,
  { expectNativePause = false, guardOnly = false } = {}) {
  const { micFrames, agentFrames, audioClockDriftMs, wallClockOffsetMs, hostClock } = observation;
  assert.ok(Math.abs(wallClockOffsetMs) <= 10, 'Browser epoch and host wall clock diverged');
  assert.ok(hostClock && Math.abs(hostClock.offsetMs) + hostClock.halfRttMs <= 45, 'Host clock anchor too uncertain');
  const cross = (time) => Math.round(time - hostClock.offsetMs);
  const events = workerLog.split('\x1b').flatMap((segment) => [...segment.matchAll(/BARGE (\d+) ([\w-]+) ([^\r\n]+)/g)])
    .map(([, time, type, value]) => ({ time: +time, type, value: value.trim() }))
    .filter(({ time }) => cross(time) >= micFrames[0][0] && cross(time) <= micFrames.at(-1)[0]);
  const find = (type, value) => events.find((event) => event.type === type && event.value === value)?.time;
  const interruptionMinDuration = events.find(({ type }) => type === 'min-duration')?.value;
  if (expectedMinDuration !== undefined) {
    assert.equal(interruptionMinDuration, expectedMinDuration, 'Wrong worker detection arm');
  }
  const audible = (frames, start, end) => frames.filter(([time, rms]) =>
    time >= start && time <= end && rms >= .005).map(([time]) => time);
  const normal = find('say', 'normal');
  const challenge = find('say', 'challenge');
  const recovery = guardOnly ? agentFrames.at(-1)[0] + hostClock.offsetMs : find('say', 'recovery');
  const micOnset = audible(micFrames, cross(challenge), cross(recovery))[0];
  const detected = events.find(({ type, value, time }) =>
    type === 'user' && value === 'speaking' && time >= challenge && time < recovery)?.time;
  assert.ok(!events.some(({ type }) => type === 'error'), 'AgentSession reported a runtime error');
  assert.ok(audible(agentFrames, cross(normal), cross(find('normal', 'finished')) + 300).length >= 30, 'Normal response not heard');
  if (guardOnly) {
    const finish = find('challenge', 'finished');
    const interrupted = find('challenge', 'interrupted');
    const output = events.find(({ type, time }) => type === 'output-interrupted' && time > challenge);
    const pause = detected && events.find(({ type, value, time }) =>
      type === 'agent' && value === 'listening' && time >= detected && time < (output?.time ?? recovery))?.time;
    const resumed = find('false-resumed', 'True');
    const resumedAudio = resumed && audible(agentFrames, cross(resumed), cross(output?.time ?? recovery))[0];
    const preResumeAudio = resumed && audible(agentFrames, micOnset - 200, cross(resumed) - 1).at(-1);
    const browserGapMs = resumedAudio && preResumeAudio ? resumedAudio - preResumeAudio : null;
    const disturbance = audible(micFrames, cross(challenge), cross(output?.time ?? recovery));
    return {
      stimulusObserved: noiseControl
        ? disturbance.length >= 2 && disturbance.at(-1) - disturbance[0] >= 500
        : Boolean(micOnset && audible(agentFrames, micOnset - 230, micOnset + 100).length >= 3),
      falseInterruption: Boolean(pause || interrupted || resumed),
      resumed: Boolean(resumed), challengeFinished: Boolean(finish), challengeInterrupted: Boolean(interrupted),
      recoveredClip: Boolean(finish && !interrupted && browserGapMs >= 300),
      pauseToBrowserResumeMs: pause && resumedAudio ? resumedAudio - cross(pause) : null,
      browserGapMs, interruptionMinDuration,
    };
  }
  assert.ok(audible(agentFrames, cross(recovery), cross(find('recovery', 'finished')) + 300).length >= 30,
    'Recovery response not heard');
  if (noiseControl) {
    const disturbance = audible(micFrames, cross(challenge), cross(find('challenge', 'finished')));
    assert.ok(disturbance.length >= 2 && disturbance.at(-1) - disturbance[0] >= 500,
      'Both brief disturbances must reach the microphone tap');
    assert.ok(find('challenge', 'finished') &&
      !events.some(({ type, value, time }) => time < recovery &&
        ((type === 'output-interrupted' && value.startsWith('True ')) || type === 'false-resumed')),
    'A brief disturbance cut off the response');
    return { prematureInterruption: false, interruptionMinDuration };
  }
  assert.ok(micOnset > cross(challenge) && cross(detected) >= micOnset &&
    audible(agentFrames, micOnset - 230, micOnset + 100).length >= 3, 'Speech did not overlap challenge audio');
  if (resume) {
    const resumed = find('false-resumed', 'True');
    if (resumed === undefined) {
      const paused = events.find(({ type, value, time }) => type === 'agent' && value === 'listening' && time > detected);
      const cancelled = events.find(({ type, value }) => type === 'output-interrupted' && value.startsWith('True '));
      const cutoff = audible(agentFrames, micOnset - 200, recovery - 200).at(-1);
      assert.ok(paused && cancelled && find('challenge', 'interrupted') && recovery - cutoff >= 500,
        'No native resume or verifiable cancellation after the brief input');
      return { detectionMs: cross(detected) - micOnset, interruptionMs: cutoff - micOnset,
        falseInterruption: true, resumed: false, nativePauseMs: cross(paused.time) - micOnset,
        detectionToCancelMs: cancelled.time - detected, staleAudioMs: Math.max(0, cutoff - cross(cancelled.time)),
        workerPlayoutSeconds: +cancelled.value.split(' ')[1], audioClockDriftMs, hostClock };
    }
    const before = audible(agentFrames, micOnset - 200, cross(resumed) - 1).at(-1);
    const after = audible(agentFrames, cross(resumed), cross(find('challenge', 'finished')) + 200)[0];
    assert.ok(after - before >= 300 && find('challenge', 'finished') &&
      !events.some(({ type, value }) => type === 'output-interrupted' && value.startsWith('True ')),
    'Native resume did not finish after a measurable browser audio gap');
    return { falseInterruption: true, resumed: true, detectionMs: cross(detected) - micOnset,
      resumedAfterMs: cross(resumed) - micOnset, browserGapMs: after - before, audioClockDriftMs, hostClock };
  }
  const cancellation = events.find(({ type, value }) => type === 'output-interrupted' && value.startsWith('True '));
  assert.ok(cancellation && find('challenge', 'interrupted') && cancellation.time >= detected, 'Missing native cancellation');
  const pause = expectNativePause
    ? events.find(({ type, value, time }) => type === 'agent' && value === 'listening' && time >= detected &&
      time < cancellation.time)?.time : undefined;
  if (expectNativePause) assert.ok(pause && !find('false-resumed', 'True'), 'Expected native pause followed by cancellation');
  const cutoff = audible(agentFrames, micOnset - 200, cross(recovery) - 200).at(-1);
  assert.ok(cutoff >= micOnset && cutoff <= cross(pause ?? cancellation.time) + 1000 && cross(recovery) - cutoff >= 500,
    'Browser output did not stop before the next response');
  const micFrame = micFrames.find(([time]) => time === micOnset);
  const endFrame = agentFrames.find(([time]) => time === cutoff);
  const sampleClockMs = endFrame[2] - micFrame[2];
  const outputClockMs = endFrame[3] !== null && micFrame[3] !== null ? endFrame[3] - micFrame[3] : null;
  assert.ok(Number.isFinite(sampleClockMs) && Math.abs(sampleClockMs - (cutoff - micOnset)) <= 40,
    'Audio clock shifted during the measured interruption');
  return { detectionMs: cross(detected) - micOnset, interruptionMs: cutoff - micOnset,
    detectionToCancelMs: cancellation.time - detected,
    ...(pause ? { detectionToPauseMs: pause - detected, residualAfterPauseMs: cutoff - cross(pause) }
      : { staleAudioMs: Math.max(0, cutoff - cross(cancellation.time)) }),
    sampleClockMs, outputClockMs, workerPlayoutSeconds: +cancellation.value.split(' ')[1],
    interruptionMinDuration, audioClockDriftMs, hostClock };
}

export function measureVietNote(observation, events, workerLog, {
  guard, endpointOnly, endpointMatrix, endpointMs = 500,
} = {}) {
  const starts = events.filter(({ event }) => event === 'vad_start');
  const finals = events.filter(({ event }) => event === 'final');
  const padded = events.filter(({ event, pad_samples }) => event === 'flush' && pad_samples > 0);
  const config = events.find(({ event }) => event === 'config');
  assert.equal(config?.endpointing.mode, 'fixed');
  assert.deepEqual([config.endpointing.min_delay, config.endpointing.max_delay, config.vad_min_silence],
    [endpointMs / 1000, 1, endpointMs / 1000]);
  assert.deepEqual([config.input_frame_ms, config.vad_min_speech, config.vad_activation_threshold,
    config.interruption.min_duration], [20, .032, .5, .08]);
  assert.equal(config.interruption.mode, 'vad');
  assert.equal(config.interruption.false_interruption_timeout, .6);
  assert.equal(config.interruption.resume_false_interruption, true);
  assert.ok(observation.hostClock && Math.abs(observation.hostClock.offsetMs) + observation.hostClock.halfRttMs <= 45,
    'Host clock anchor too uncertain');
  const commits = events.filter(({ event }) => event === 'commit');
  const decodedFinals = events.filter(({ event, has_final }) => event === 'decoded' && has_final);
  const forwarded = events.filter(({ event }) => event === 'final_forwarded');
  const dropped = events.filter(({ event }) => event === 'stale_final_dropped');
  const finalLedger = forwarded.length || dropped.length ? forwarded : decodedFinals;
  const cross = (time) => time - observation.hostClock.offsetMs;
  const turns = starts.map((start) => {
    const { generation } = start;
    const end = events.find(({ event, generation }) => event === 'vad_end' && generation === start.generation);
    const interim = events.find(({ event, epoch_ms }) => event === 'interim' &&
      epoch_ms >= start.epoch_ms && epoch_ms < end?.epoch_ms);
    const finalIndex = finalLedger.findIndex((event) => event.generation === generation);
    const decoded = decodedFinals.find((event) => event.generation === generation);
    const final = finals[finalIndex];
    const flush = padded.find((event) => event.generation === generation);
    const queued = events.find((event) => event.event === 'flush_queued' && event.generation === generation);
    const commit = commits.find((event) => event.generation === generation);
    if (!end || !decoded || !final || !flush) return { generation, hasFinal: false };
    const mic = observation.micFrames.filter(([time, rms]) =>
      rms >= .005 && time >= cross(start.epoch_ms) - 700 && time <= cross(end.epoch_ms) + 80);
    const micEnd = mic.at(-1)?.[0];
    return {
      generation, hasFinal: true, micSamples: mic.length,
      staleFinal: final.epoch_ms < decoded.epoch_ms ||
        final.epoch_ms >= (starts.find((event) => event.generation > generation)?.epoch_ms ?? Infinity),
      speechToFirstInterimMs: interim && mic.length ? cross(interim.epoch_ms) - mic[0][0] : null,
      speechEndToVadMs: micEnd === undefined ? null : cross(end.epoch_ms) - micEnd,
      vadEndToFlushMs: flush.epoch_ms - end.epoch_ms,
      vadEndToFlushQueuedMs: queued ? queued.epoch_ms - end.epoch_ms : null,
      flushQueueMs: queued ? flush.epoch_ms - queued.epoch_ms : null,
      finishMs: decoded.epoch_ms - flush.epoch_ms,
      flushToFinalMs: final.epoch_ms - flush.epoch_ms,
      speechEndToFinalMs: micEnd === undefined ? null : cross(final.epoch_ms) - micEnd,
      speechEndToCommitMs: commit && micEnd !== undefined ? cross(commit.epoch_ms) - micEnd : null,
      vadEndToFinalMs: final.epoch_ms - end.epoch_ms,
    };
  });
  const resources = events.find(({ event }) => event === 'resources');
  const processCpuPercent = resources ? resources.cpu_seconds / resources.wall_seconds * 100 : null;
  const evidence = { config: { ...config, session_id: undefined }, turns, finalCount: finals.length,
    duplicateFinalCount: finalLedger.length - new Set(finalLedger.map(({ generation }) => generation)).size,
    staleFinalCount: turns.filter(({ staleFinal }) => staleFinal).length,
    droppedStaleGenerations: dropped.map(({ generation }) => generation),
    committedGenerations: commits.map(({ generation }) => generation), peakRamBytes: resources?.peak_rss_bytes,
    processCpuPercent, processCpuPercentOfHostCapacity: resources ? processCpuPercent / resources.logical_cpus : null };
  console.log(JSON.stringify({ mode: 'vietnote-endpointing', ...evidence }));
  if (endpointMatrix) {
    assert.ok(starts.length > 0 && finals.length > 0, 'Endpointing playlist produced no transcripts');
    assert.equal(finalLedger.length, finals.length, 'Forwarded and published final counts differ');
    assert.equal(evidence.duplicateFinalCount + evidence.staleFinalCount, 0, 'Duplicate or stale final detected');
    assert.ok(commits.length > 0 && !events.some(({ event }) => event === 'unexpected_commit'),
      'Endpointing playlist did not yield valid commits');
    return;
  }
  if (guard === 'noise' || guard === 'resume') {
    assert.equal(finals.length, 0, 'Disturbance produced a false transcript');
    assert.equal(commits.length, 0, 'Disturbance produced a false turn');
    assert.ok(!events.some(({ event }) => event === 'unexpected_commit'), 'Disturbance produced a stale turn');
    return;
  }
  assert.equal(finals.length, 2, 'Expected exactly two final transcripts');
  const expected = [1, 2];
  assert.deepEqual(starts.map(({ generation }) => generation), expected);
  assert.deepEqual(finalLedger.map(({ generation }) => generation), expected);
  assert.ok(padded.every(({ pad_samples }) => pad_samples === 10240), 'Unexpected finalization padding');
  assert.deepEqual(evidence.committedGenerations, expected);
  assert.ok(!events.some(({ event }) => event === 'unexpected_commit'), 'A stale turn reached the agent');
  assert.ok(turns.filter(({ hasFinal }) => hasFinal).every(({ staleFinal, micSamples, speechToFirstInterimMs }) =>
    !staleFinal && micSamples >= 20 && speechToFirstInterimMs !== null), 'Missing or stale transcript evidence');
  if (endpointOnly) return;
  const secondReply = [...workerLog.matchAll(/BARGE (\d+) say second-reply/g)]
    .map(([, time]) => +time).find((time) => time >= finals[1].epoch_ms);
  assert.ok(secondReply && observation.agentFrames.filter(([time, rms]) =>
    rms >= .005 && time >= cross(secondReply) && time <= cross(secondReply) + 2400).length >= 30,
  'Second committed turn did not yield audible playback');
  const secondFinished = [...workerLog.matchAll(/BARGE (\d+) second-reply finished/g)]
    .some(([, time]) => +time >= secondReply && cross(+time) <= observation.agentFrames.at(-1)[0] + 300);
  assert.ok(secondFinished, 'Second prerecorded response did not finish');
  assert.ok(resources?.peak_rss_bytes > 0 && resources.wall_seconds > 0);
}

export function measureAoede({ agentFrames, micFrames, hostClock, wallClockOffsetMs }, events, workerLog) {
  const select = (event) => events.filter((entry) => entry.event === event);
  const config = select('config')[0];
  assert.equal(config.interruption.mode, 'vad');
  assert.deepEqual([config.vad_min_silence, config.endpointing.min_delay, config.endpointing.max_delay,
    config.input_frame_ms, config.vad_min_speech, config.vad_activation_threshold, config.interruption.min_duration],
  [.5, .5, 1, 20, .032, .5, .08]);
  assert.ok(hostClock && Math.abs(hostClock.offsetMs) + hostClock.halfRttMs <= 45, 'Host clock anchor too uncertain');
  assert.ok(Math.abs(wallClockOffsetMs) <= 10, 'Browser epoch and host wall clock diverged');
  const cross = (epoch) => epoch - hostClock.offsetMs;
  const finals = select('final');
  assert.equal(finals.length, 2);
  assert.deepEqual(select('commit').map(({ generation }) => generation), [1, 2]);
  assert.equal(select('unexpected_commit').length + select('stale_final_dropped').length, 0);
  const starts = select('vad_start');
  const ends = select('vad_end');
  assert.equal(starts.length, 2);
  assert.equal(ends.length, 2);

  const responses = select('tts_response');
  const playback = select('tts_response_done');
  const requests = select('tts_request');
  assert.deepEqual(responses.map(({ label, generation }) => [label, generation]), [
    ['greeting', null], ['reply-1', 1], ['reply-2', 2],
  ]);
  assert.deepEqual(playback.map(({ label, interrupted }) => [label, interrupted]), [
    ['greeting', true], ['reply-1', false], ['reply-2', false],
  ]);
  assert.equal(requests.length, 3);
  assert.equal(new Set(requests.map(({ request_id }) => request_id)).size, 3);
  assert.ok(requests.every(({ streaming }) => streaming));
  assert.equal(select('tts_error').length, 0);

  const audible = (frames, from, to, threshold) =>
    frames.filter(([time, rms]) => time >= from && time <= to && rms >= threshold);
  const turns = starts.map(({ epoch_ms }, index) => audible(micFrames, cross(epoch_ms) - 650,
    cross(ends[index].epoch_ms), .005));
  assert.ok(turns.every((frames) => frames.length >= 5), 'Missing a user utterance in the published mic tap');
  const measured = requests.map(({ request_id, epoch_ms }, index) => {
    const first = select('tts_first_pcm').find((entry) => entry.request_id === request_id);
    const done = select('tts_synthesis_done').find((entry) => entry.request_id === request_id);
    const cancelled = select('tts_cancelled').find((entry) => entry.request_id === request_id);
    const received = audible(agentFrames, cross(epoch_ms), cross(playback[index].epoch_ms) + 250, .002);
    assert.ok(first && received.length >= 15, 'Missing received Aoede audio');
    if (index > 0) assert.ok(done && !cancelled && done.chunks > 1, 'A reply did not complete streaming');
    const [observedAt, , frameTime, outputAt] = received[0];
    assert.ok(Number.isFinite(outputAt) && Math.abs(outputAt - observedAt) <= 80,
      'Browser audio output timestamp is inconsistent with the worklet observation');
    return {
      label: responses[index].label,
      ttfaMs: first.epoch_ms - epoch_ms,
      synthesisMs: done ? done.epoch_ms - epoch_ms : null,
      cancelledAtMs: cancelled ? cancelled.epoch_ms - epoch_ms : null,
      chunks: done?.chunks ?? cancelled?.chunks ?? null,
      firstPcmToClientMs: Math.round(outputAt - cross(first.epoch_ms)),
      clientBeforeLastPcmMs: done ? Math.round(cross(done.last_pcm_epoch_ms) - outputAt) : null,
      speechEndToClientMs: index ? frameTime - turns[index - 1].at(-1)[2] : null,
      firstClientMs: observedAt,
      firstClientFrameMs: frameTime,
      receivedAudibleFrames: received.length,
    };
  });
  assert.ok(measured.some(({ clientBeforeLastPcmMs }) => clientBeforeLastPcmMs > 45),
    'Browser audio did not precede the last provider PCM beyond clock uncertainty');
  const micOnset = turns[0][0][0];
  assert.ok(audible(agentFrames, micOnset - 260, micOnset + 100, .002).length >= 3,
    'The barge-in stimulus did not overlap the greeting');
  const greetingTail = audible(agentFrames, micOnset, measured[1].firstClientMs - 1, .002).at(-1);
  const cutoffFrameMs = greetingTail?.[2] ?? turns[0][0][2];
  const silentGapMs = measured[1].firstClientFrameMs - cutoffFrameMs;
  assert.ok(silentGapMs >= 350, 'Audio remained audible too close to the next reply');
  assert.ok(![...workerLog.matchAll(/BARGE (\d+) false-resumed True/g)]
    .some(([, time]) => +time >= responses[0].epoch_ms && +time <= responses[1].epoch_ms),
  'The interrupted greeting resumed before the next turn');
  return {
    mode: 'aoede-tts', finals: finals.map(({ text }) => text), measured,
    interruptionMs: cutoffFrameMs - turns[0][0][2], silentGapMs, hostClockHalfRttMs: hostClock.halfRttMs,
    resources: select('resources')[0] ?? null,
  };
}

export async function measureOutput(page, receiver, nextLine) {
  await armBrowserOutput(page);
  const pythonClock = [];
  const browserClock = [];
  for (let i = 0; i < 5; i += 1) {
    pythonClock.push(await sampleClock(async () => {
      receiver.stdin.write('clock\n');
      return (await nextLine()).epoch_ms;
    }));
    browserClock.push(await sampleClock(() => page.evaluate(() => performance.timeOrigin + performance.now())));
  }
  const best = (samples) => samples.sort((a, b) => a.halfRtt - b.halfRtt)[0];
  const python = best(pythonClock);
  const browser = best(browserClock);
  const playbackStart = await page.evaluate(() => window.qaOutput.element.currentTime);
  receiver.stdin.write('play\n');
  const published = await nextLine();
  await sleep(250);
  const decoded = await page.evaluate(async ({ playbackStart }) => {
    const state = window.qaOutput;
    const { element, envelope, firstPcmEpochMs, firstRtpEpochMs, playingEpochMs, rtp } = state;
    const playback = { advancedSeconds: element.currentTime - playbackStart,
      paused: element.paused, muted: element.muted, readyState: element.readyState };
    await state.cleanup();
    return { envelope, firstPcmEpochMs, firstRtpEpochMs, playingEpochMs, rtp, playback };
  }, { playbackStart });
  const match = compareEnvelope(published.envelope, decoded.envelope);
  const submitted = published.first_submit_epoch_ms - python.offset;
  const latency = (epoch) => epoch - browser.offset - submitted;
  const results = {
    fixtureSeconds: published.fixture_seconds, publishedSeconds: published.published_seconds,
    publishedFrames: published.published_frames, queueMs: published.queue_ms,
    maxSubmitGapMs: published.max_submit_gap_ms,
    firstRtpObservedMs: latency(decoded.firstRtpEpochMs),
    firstNonSilentPcmObservedMs: latency(decoded.firstPcmEpochMs),
    playbackPlayingObservedMs: latency(decoded.playingEpochMs),
    clockHalfRttSumMs: python.halfRtt + browser.halfRtt,
    receivedSeconds: decoded.rtp?.totalSamples / 48000,
    jitterBufferEmittedSeconds: decoded.rtp?.emittedSamples / 48000,
    rtp: decoded.rtp, playback: decoded.playback, ...match,
  };
  console.log(JSON.stringify({ output: results }));
  assert.ok(Number.isFinite(results.firstRtpObservedMs) && Number.isFinite(results.firstNonSilentPcmObservedMs));
  assert.ok(results.receivedSeconds >= results.publishedSeconds - 0.15);
  assert.ok(results.correlation >= 0.65 && results.longestMissingMs <= 80);
  assert.ok(!decoded.playback.paused && !decoded.playback.muted && decoded.playback.readyState >= 2);
  assert.ok(Number.isFinite(results.playbackPlayingObservedMs) && decoded.playback.advancedSeconds >= results.publishedSeconds - 0.15);
}
