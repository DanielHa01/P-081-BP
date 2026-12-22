import type { TranscriptEntry } from '../model/types';
import { journalTranscript } from './voice-wire';

type EventPage = Record<string, unknown>;

export function mergeTranscript(...sources: TranscriptEntry[][]): TranscriptEntry[] {
  const byId = new Map<string, TranscriptEntry>();
  const bySequence = new Set<number>();
  for (const source of sources) {
    for (const entry of source) {
      if (entry.text === '[redacted]') continue;
      if (byId.has(entry.id) || (entry.journalSeq !== undefined && bySequence.has(entry.journalSeq))) continue;
      byId.set(entry.id, entry);
      if (entry.journalSeq !== undefined) bySequence.add(entry.journalSeq);
    }
  }
  const entries = [...byId.values()];
  // A live stream already interleaves durable customer turns with transient AI captions.
  return sources.filter(source => source.length).length < 2
    ? entries : entries.sort((a, b) => (a.journalSeq ?? Infinity) - (b.journalSeq ?? Infinity));
}

export async function readVoiceJournal(
  callId: string,
  after: number,
  listEvents: (callId: string, after: number) => Promise<EventPage>,
  isCurrent: () => boolean,
  accept: (entries: TranscriptEntry[], cursor: number) => void,
) {
  let cursor = after;
  while (isCurrent()) {
    const page = await listEvents(callId, cursor);
    if (!isCurrent()) return;
    if (page.resync_required || !Array.isArray(page.events)) throw new Error('Journal unavailable');
    const next = page.next_after_seq;
    if (typeof next !== 'number' || !Number.isSafeInteger(next) || next < cursor || (page.has_more && next === cursor)) {
      throw new Error('Journal cursor did not advance');
    }
    const entries = page.events.flatMap((raw) => {
      if (!raw || typeof raw !== 'object' || typeof raw.seq !== 'number' || raw.seq <= cursor || raw.seq > next) return [];
      const entry = journalTranscript(raw, callId);
      return entry ? [entry] : [];
    });
    accept(entries, next);
    if (!page.has_more) return;
    cursor = next;
  }
}
