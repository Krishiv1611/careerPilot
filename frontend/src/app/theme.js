const key = 'cp-theme';
const values = new Set(['system', 'light', 'dark']);
const changeEvent = 'careerpilot-theme';
const systemQuery = '(prefers-color-scheme: dark)';

function browserStorage() {
  try {
    return typeof window === 'undefined' ? undefined : window.localStorage;
  } catch {
    return undefined;
  }
}

export function getThemePreference(storage = browserStorage()) {
  try {
    const value = storage?.getItem(key);
    return values.has(value) ? value : 'system';
  } catch {
    return 'system';
  }
}

export function setThemePreference(preference, storage = browserStorage()) {
  if (!values.has(preference)) return;
  try {
    storage?.setItem(key, preference);
  } catch {
    return;
  }
  if (typeof window !== 'undefined') window.dispatchEvent(new Event(changeEvent));
}

export function subscribeThemePreference(listener) {
  window.addEventListener(changeEvent, listener);
  window.addEventListener('storage', listener);
  return () => {
    window.removeEventListener(changeEvent, listener);
    window.removeEventListener('storage', listener);
  };
}

export function applyTheme(preference, matchMediaFn = (query) => window.matchMedia?.(query)) {
  const root = document.documentElement;
  if (preference === 'light' || preference === 'dark') {
    root.dataset.theme = preference;
    return () => {};
  }
  const media = matchMediaFn(systemQuery);
  const update = ({ matches }) => { root.dataset.theme = matches ? 'dark' : 'light'; };
  update({ matches: media?.matches ?? false });
  media?.addEventListener('change', update);
  return () => media?.removeEventListener('change', update);
}
