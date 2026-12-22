/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string;
  readonly VITE_GSM_WEB_SESSION?: string;
  readonly VITE_VIETMAP_TILEMAP_KEY?: string;
  readonly VITE_CLOUDINARY_CLOUD_NAME?: string;
  readonly VITE_CLOUDINARY_UPLOAD_PRESET?: string;
  readonly VITE_CLOUDINARY_FOLDER?: string;
  readonly VITE_VOICE_TURN_TAKING?: string;
  readonly VITE_GSM_STAGING_LIVEKIT?: string;
  readonly VITE_QA_DIAGNOSTICS?: string;
}
