import { useCallback, useEffect, useRef, useState } from 'react';

const idle = { status: 'idle', data: null, error: null };

export function useRequest() {
  const [state, setState] = useState(idle);
  const active = useRef(null);

  useEffect(() => () => active.current?.abort(), []);

  const reset = useCallback(() => {
    active.current?.abort();
    active.current = null;
    setState(idle);
  }, []);

  const run = useCallback(async (operation) => {
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    setState({ status: 'loading', data: null, error: null });
    try {
      const data = await operation(controller.signal);
      if (!controller.signal.aborted) setState({ status: 'success', data, error: null });
    } catch (error) {
      if (!controller.signal.aborted) setState({ status: 'error', data: null, error });
    } finally {
      if (active.current === controller) active.current = null;
    }
  }, []);

  return { ...state, reset, run };
}
