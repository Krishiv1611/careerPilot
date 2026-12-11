import { useEffect, useReducer, useState } from 'react';

export function useResource(loader) {
  const [version, reload] = useReducer((value) => value + 1, 0);
  const [result, setResult] = useState(null);

  useEffect(() => {
    if (!loader) return undefined;
    let current = true;

    async function load() {
      try {
        const data = await loader();
        if (current) setResult({ loader, version, data });
      } catch (error) {
        if (current) setResult({ loader, version, error });
      }
    }

    load();
    return () => { current = false; };
  }, [loader, version]);

  const ready = result?.loader === loader && result?.version === version;
  return {
    data: ready ? result.data : undefined,
    error: ready ? result.error : undefined,
    loading: Boolean(loader) && !ready,
    reload,
  };
}
