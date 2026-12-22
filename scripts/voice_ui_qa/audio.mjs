export const RATE = 16000;
export const FRAME_SAMPLES = 320;
const MAX_RESPONSE_FRAMES = 4500;

export function encodeFrame(samples) {
  if (samples.length > FRAME_SAMPLES) throw new Error('Khung PCM quá dài.');
  const bytes = new Uint8Array(FRAME_SAMPLES * 2);
  const view = new DataView(bytes.buffer);
  for (let i = 0; i < samples.length; i++) {
    const sample = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(i * 2, Math.round(sample * (sample < 0 ? 32768 : 32767)), true);
  }
  return btoa(String.fromCharCode(...bytes));
}

export class ResponseAudio {
  constructor({ response_id, audio_epoch }) {
    this.id = response_id;
    this.epoch = audio_epoch;
    this.frames = [];
    this.finished = false;
  }

  matches({ response_id, audio_epoch }) {
    return response_id === this.id && audio_epoch === this.epoch;
  }

  add(payload) {
    if (!this.matches(payload) || this.finished) return false;
    const { chunk_index, pcm_s16le_base64 } = payload;
    if (!Number.isInteger(chunk_index) || chunk_index < 0 || typeof pcm_s16le_base64 !== 'string') {
      throw new Error('Khung audio phản hồi sai định dạng.');
    }
    if (this.frames[chunk_index] === pcm_s16le_base64) return true;
    if (chunk_index !== this.frames.length || chunk_index >= MAX_RESPONSE_FRAMES ||
        atob(pcm_s16le_base64).length !== FRAME_SAMPLES * 2) {
      throw new Error('Khung audio phản hồi bị thiếu hoặc sai định dạng.');
    }
    this.frames.push(pcm_s16le_base64);
    return true;
  }

  finish(payload) {
    if (!this.matches(payload) || this.finished) return null;
    if (!this.frames.length || payload.last_chunk_index !== this.frames.length - 1) {
      throw new Error('Chưa nhận đủ khung audio phản hồi.');
    }
    this.finished = true;
    return this.frames.map((frame) => {
      const bytes = Uint8Array.from(atob(frame), (character) => character.charCodeAt(0));
      const view = new DataView(bytes.buffer);
      return Float32Array.from({ length: FRAME_SAMPLES }, (_, i) => view.getInt16(i * 2, true) / 32768);
    });
  }
}
