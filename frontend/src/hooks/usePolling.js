import { useCallback, useEffect, useRef, useState } from 'react'

// Intervalo de actualización del dashboard (≈ ciclo de medición del ESP32).
export const POLL_INTERVAL_MS = 10_000

/**
 * Ejecuta `fetcher(signal)` al montar y cada `intervalMs`.
 * Cancela la petición en curso y el intervalo al desmontar o al cambiar `key`.
 */
export function usePolling(fetcher, intervalMs = POLL_INTERVAL_MS, key = '') {
  const [state, setState] = useState({ data: undefined, error: null, loading: true })
  const fetcherRef = useRef(fetcher)
  fetcherRef.current = fetcher
  const controllerRef = useRef(null)

  const run = useCallback(async () => {
    controllerRef.current?.abort()
    const controller = new AbortController()
    controllerRef.current = controller
    try {
      const data = await fetcherRef.current(controller.signal)
      if (!controller.signal.aborted) setState({ data, error: null, loading: false })
    } catch (error) {
      if (error.name === 'AbortError' || controller.signal.aborted) return
      // Se conservan los últimos datos válidos para no vaciar la pantalla.
      setState((prev) => ({ data: prev.data, error, loading: false }))
    }
  }, [])

  useEffect(() => {
    setState((prev) => ({ ...prev, loading: true }))
    run()
    const id = setInterval(run, intervalMs)
    return () => {
      clearInterval(id)
      controllerRef.current?.abort()
    }
  }, [run, intervalMs, key])

  return { ...state, refresh: run }
}
