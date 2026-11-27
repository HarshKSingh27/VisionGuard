import { useCallback, useEffect, useRef, useState } from 'react';
import { extractErrorMessage } from '../utils/formatters';

/**
 * Generic API execution hook with loading, error, and data state management.
 */
export function useApi(apiFn, options = {}) {
  const { initialData = null, throwOnError = false } = options;
  const [data, setData] = useState(initialData);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const apiFnRef = useRef(apiFn);
  const throwOnErrorRef = useRef(throwOnError);
  const mountedRef = useRef(true);

  useEffect(() => {
    apiFnRef.current = apiFn;
  }, [apiFn]);

  useEffect(() => {
    throwOnErrorRef.current = throwOnError;
  }, [throwOnError]);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const execute = useCallback(async (...args) => {
    setLoading(true);
    setError(null);
    try {
      const result = await apiFnRef.current(...args);
      if (mountedRef.current) {
        setData(result);
      }
      return result;
    } catch (err) {
      const message = extractErrorMessage(err);
      if (mountedRef.current) {
        setError(message);
      }
      if (throwOnErrorRef.current) {
        throw err;
      }
      return null;
    } finally {
      if (mountedRef.current) {
        setLoading(false);
      }
    }
  }, []);

  const reset = useCallback(() => {
    setData(initialData);
    setError(null);
    setLoading(false);
  }, [initialData]);

  return { data, loading, error, execute, setData, reset };
}

export default useApi;
