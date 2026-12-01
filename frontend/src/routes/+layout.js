// Reine Browser-App: kein Server-Rendering, kein Vorab-Rendern. FastAPI liefert index.html für jede Seite.
export const ssr = false;
export const prerender = false;
export const trailingSlash = 'never';
