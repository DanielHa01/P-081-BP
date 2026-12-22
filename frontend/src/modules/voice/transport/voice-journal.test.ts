import { expect, it, vi } from 'vitest';
import { readVoiceJournal } from './voice-journal';

const page = (cursor: number, hasMore: boolean) => ({
  events: [], next_after_seq: cursor, has_more: hasMore, resync_required: false,
});

it('discards a page still in flight when the operator changes calls', async () => {
  let finishPage!: (value: ReturnType<typeof page>) => void;
  const laterPage = new Promise<ReturnType<typeof page>>((resolve) => { finishPage = resolve; });
  const listEvents = vi.fn(async (_id: string, cursor: number) => cursor === 0 ? page(10, true) : laterPage);
  const accept = vi.fn();
  let assigned = true;
  const pending = readVoiceJournal('previous-call', 0, listEvents, () => assigned, accept);
  await vi.waitFor(() => expect(listEvents).toHaveBeenLastCalledWith('previous-call', 10));
  assigned = false;
  finishPage(page(20, true));
  await pending;
  expect(accept.mock.calls).toEqual([[[], 10]]);
  expect(listEvents).toHaveBeenCalledTimes(2);
});

it('retains the pages already delivered when a later page fails and permits a fresh read', async () => {
  const accept = vi.fn();
  const listEvents = vi.fn()
    .mockResolvedValueOnce(page(10, true))
    .mockRejectedValueOnce(new Error('Offline'))
    .mockResolvedValueOnce(page(10, true))
    .mockResolvedValueOnce(page(20, false));
  await expect(readVoiceJournal('call', 0, listEvents, () => true, accept)).rejects.toThrow('Offline');
  expect(accept.mock.calls).toEqual([[[], 10]]);
  await readVoiceJournal('call', 0, listEvents, () => true, accept);
  expect(accept.mock.calls).toEqual([[[], 10], [[], 10], [[], 20]]);
});
