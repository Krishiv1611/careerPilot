const AUTH_PAGES = ['/login', '/signup', '/forgot-password', '/reset-password', '/verify-email'];
const NO_REDIRECT_CALLS = new Set(['/auth/login', '/auth/signup', '/auth/logout', '/auth/password/forgot', '/auth/password/reset', '/auth/verify']);
const DEFAULT_AFTER_LOGIN = '/dashboard';

const isAuthPage = (pathname) => AUTH_PAGES.some((page) => pathname === page || pathname.startsWith(`${page}/`));

// Where to send someone whose session ended, remembering where they were.
export function buildLoginRedirect(pathname, search) {
  if (isAuthPage(pathname)) return '/login';
  return `/login?next=${encodeURIComponent(`${pathname}${search || ''}`)}`;
}

// The ?next= target after login — only same-origin relative paths.
export function safeNextPath(search) {
  const next = new URLSearchParams(search || '').get('next');
  if (!next || !next.startsWith('/') || next.startsWith('//') || next.startsWith('/\\')) {
    return DEFAULT_AFTER_LOGIN;
  }
  return next;
}

export function shouldRedirectOn401(requestUrl, pathname, method = 'get') {
  if (isAuthPage(pathname)) return false;
  const [path] = String(requestUrl || '').split('?');
  const isBootstrap = method.toLowerCase() === 'get' && path === '/auth/me';
  return !isBootstrap && !NO_REDIRECT_CALLS.has(path);
}
