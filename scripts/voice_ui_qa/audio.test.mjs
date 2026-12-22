import assert from 'node:assert/strict';
import { test } from 'node:test';
import { ResponseAudio, encodeFrame } from './audio.mjs';

const response = { response_id: 'response', audio_epoch: 3 };
const frame = encodeFrame(Float32Array.of(-1, .5, 1));
const chunk = (chunk_index) => ({ ...response, chunk_index, pcm_s16le_base64: frame });

test('encodes mono PCM16 little-endian, zero padding to a 20 ms frame', () => {
  const bytes = Buffer.from(frame, 'base64');
  assert.equal(bytes.length, 640);
  assert.deepEqual([0, 2, 4, 6].map((offset) => bytes.readInt16LE(offset)), [-32768, 16384, 32767, 0]);
});

test('requires the same response and all ordered chunks before playback', () => {
  const audio = new ResponseAudio(response);
  assert.equal(audio.add({ ...chunk(0), audio_epoch: 2 }), false);
  assert.equal(audio.add(chunk(0)), true);
  assert.equal(audio.add(chunk(0)), true);
  assert.throws(() => audio.add(chunk(2)), /khung/i);
  assert.throws(() => audio.finish({ ...response, last_chunk_index: 2 }), /khung/i);
  assert.equal(audio.finish({ ...response, last_chunk_index: 0 })[0].length, 320);
  assert.equal(audio.finish({ ...response, last_chunk_index: 0 }), null);
});
