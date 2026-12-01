import adapter from '@sveltejs/adapter-static';

/** @type {import('@sveltejs/kit').Config} */
export default {
  kit: {
    // Statischer Build als Single-Page-App: FastAPI liefert für jede unbekannte Seite index.html aus.
    adapter: adapter({ pages: 'build', assets: 'build', fallback: 'index.html', precompress: false }),
    alias: {
      // Gemeinsame Bausteine für Kern und Module (Module liegen außerhalb von src/, siehe modules/*/frontend)
      $kern: 'src/lib/kern'
    }
  }
};
