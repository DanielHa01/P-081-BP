import { fileURLToPath, URL } from 'node:url';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import { defineConfig, type Plugin } from 'vite';

function releaseIdentity(): Plugin {
  const sha = process.env.VITE_GSM_RELEASE_SHA?.trim().toLowerCase();
  return {
    name: 'gsm-release-identity',
    apply: 'build',
    transformIndexHtml() {
      if (!sha) return [];
      if (!/^[0-9a-f]{7,40}(-dirty)?$/.test(sha)) throw new Error('Invalid VITE_GSM_RELEASE_SHA');
      return [{ tag: 'meta', attrs: { name: 'gsm-release-sha', content: sha }, injectTo: 'head' }];
    },
  };
}

export default defineConfig({
  plugins: [react(), tailwindcss(), releaseIdentity()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: { host: '127.0.0.1', port: 5173, strictPort: true,
    proxy: process.env.GSM_HUMAN_RELAY_QA_PROXY === '1' ? {
      '/api/': { target: 'http://api:8000', ws: true, changeOrigin: false, xfwd: false },
      '/ready': { target: 'http://api:8000', changeOrigin: false },
    } : process.env.GSM_MVP_VOICE_PROXY === '1' ? {
      '^/api/v1/voice-stream(?:$|\\?)': {
        target: 'http://127.0.0.1:8000', ws: true, changeOrigin: false, xfwd: false,
      },
    } : undefined,
    fs: { allow: [fileURLToPath(new URL('.', import.meta.url)), fileURLToPath(new URL('../docs/contracts/reference/', import.meta.url))] } },
  preview: { host: '127.0.0.1', port: 4173, strictPort: true },
  build: { sourcemap: false },
});
