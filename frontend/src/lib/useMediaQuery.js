import { useCallback, useSyncExternalStore } from 'react';

const serverSnapshot = () => false;

export function useMediaQuery(query) {
  const subscribe = useCallback((update) => {
    const media = window.matchMedia?.(query);
    media?.addEventListener('change', update);
    return () => media?.removeEventListener('change', update);
  }, [query]);
  const snapshot = () => window.matchMedia?.(query)?.matches ?? false;
  return useSyncExternalStore(subscribe, snapshot, serverSnapshot);
}

export const narrowScreen = '(max-width: 767px)';
