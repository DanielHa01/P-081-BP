export function resolveApiBaseUrl(raw: string): string {
  const value = raw.trim().replace(/\/+$/, '');
  if (value && !/^https?:\/\//.test(value) && !/^\/(?!\/)/.test(value)) {
    throw new Error('VITE_API_BASE_URL phải là HTTP(S) URL hoặc đường dẫn cùng origin.');
  }
  return value;
}

export const env = Object.freeze({
  apiBaseUrl: resolveApiBaseUrl(import.meta.env.VITE_API_BASE_URL ??
    (import.meta.env.DEV ? (globalThis.location?.hostname === '127.0.0.1' ? 'http://127.0.0.1:8000' : 'http://localhost:8000') : '')),
  webSessions: import.meta.env.VITE_GSM_WEB_SESSION === '1' ||
    (import.meta.env.MODE !== 'test' && import.meta.env.VITE_GSM_WEB_SESSION !== '0'),
  demo: import.meta.env.DEV && import.meta.env.MODE === 'demo',
  humanRelayQa: import.meta.env.DEV && import.meta.env.VITE_GSM_HUMAN_RELAY_QA === '1',
  qaControls: import.meta.env.DEV && import.meta.env.MODE === 'demo' && import.meta.env.VITE_QA_CONTROLS === '1',
  /** Public VietMap tile key. Restrict it to the application's allowed origins. */
  vietmapTileKey: import.meta.env.VITE_VIETMAP_TILEMAP_KEY?.trim() ?? '',
  cloudinaryCloudName: import.meta.env.VITE_CLOUDINARY_CLOUD_NAME?.trim() ?? 'kvl1ks7t',
  cloudinaryUploadPreset: import.meta.env.VITE_CLOUDINARY_UPLOAD_PRESET?.trim() ?? 'gsm08_customer_avatars',
  cloudinaryFolder: import.meta.env.VITE_CLOUDINARY_FOLDER?.trim() ?? 'gsm-08/avatars',
  voiceWsOrigin: import.meta.env.VITE_VOICE_WS_ORIGIN?.trim() ?? '',
  voiceTurnTaking: import.meta.env.VITE_VOICE_TURN_TAKING === '1',
  voiceLiveCaptions: import.meta.env.DEV && import.meta.env.VITE_VOICE_LIVE_CAPTIONS === '1',
  stagingLiveKit: import.meta.env.MODE !== 'demo' && import.meta.env.VITE_GSM_STAGING_LIVEKIT === '1',
  liveKitQa: import.meta.env.DEV && import.meta.env.MODE !== 'demo' && import.meta.env.VITE_QA_LIVEKIT === '1',
});
