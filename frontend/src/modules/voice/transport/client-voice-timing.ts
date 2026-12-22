type TimingClock = 'browser_monotonic' | 'audio_output_estimate' | 'audio_schedule_estimate';

export function timingFields(
  firstReceived: number, eventTime: number, clock: TimingClock, speechEnd?: number,
): { clock: TimingClock; since_first_received_ms: number; since_speech_end_ms?: number } | undefined {
  const receiveElapsed = elapsed(eventTime, firstReceived);
  if (receiveElapsed === undefined) return;
  const speechElapsed = speechEnd === undefined ? undefined : elapsed(eventTime, speechEnd);
  return {
    clock, since_first_received_ms: receiveElapsed,
    ...(speechElapsed === undefined ? {} : { since_speech_end_ms: speechElapsed }),
  };
}

function elapsed(end: number, start: number): number | undefined {
  const value = end - start;
  return Number.isFinite(value) && value >= 0 && value <= 120_000 ? Math.round(value) : undefined;
}

export function outputPerformanceTime(contextTime: number, timestamp?: AudioTimestamp): number | undefined {
  const reference = timestamp?.contextTime;
  const performanceTime = timestamp?.performanceTime;
  if (typeof reference !== 'number' || !Number.isFinite(reference) || reference < 0 ||
    typeof performanceTime !== 'number' || !Number.isFinite(performanceTime) || performanceTime <= 0) return;
  const estimate = performanceTime + (contextTime - reference) * 1000;
  return Number.isFinite(estimate) && estimate >= 0 ? estimate : undefined;
}
