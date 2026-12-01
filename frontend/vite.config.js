import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';
import { fileURLToPath } from 'node:url';

// Projektwurzel (hearth/): dort liegen modules/*/frontend und vendor/styleguides
const projekt = fileURLToPath(new URL('..', import.meta.url));

export default defineConfig({
  plugins: [sveltekit()],
  resolve: {
    // Module-Frontends liegen außerhalb von frontend/ und finden dort kein node_modules.
    // dedupe löst svelte immer aus frontend/node_modules auf (eine Svelte-Instanz für alle).
    dedupe: ['svelte']
  },
  server: {
    port: 5173,
    fs: { allow: [projekt] },
    // Lokal: Backend läuft separat auf 8091 (uvicorn), siehe README
    proxy: { '/api': 'http://127.0.0.1:8091' }
  }
});
