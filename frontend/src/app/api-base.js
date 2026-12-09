// Same-origin by default: production serves the API under /api (Vercel rewrite),
// so the httpOnly session cookie is first-party. Local dev sets VITE_BACKEND_URL.
export function resolveApiBase(env) {
  const explicit = (env?.VITE_BACKEND_URL || '').trim();
  if (!explicit) return '/api';
  return explicit.replace(/\/+$/, '');
}
