import { useCallback, useEffect, useRef, useState } from 'react'

// Intervalo de actualización del dashboard (≈ ciclo de medición del ESP32).
export const POLL_INTERVAL_MS = 10_000

// Intervalo lento usado cuando los datos no cambian (evita saturar la API).
export const SLOW_POLL_INTERVAL_MS = 60_000

/**
 * Ejecuta `fetcher(signal)` al montar y cada `intervalMs`.
 * Cancela la petición en curso y el temporizador al desmontar o al cambiar `key`.
 *
 * Modo adaptativo: si `adaptive` es true, el intervalo se espacia a
 * `slowIntervalMs` cuando los datos devueltos por `fetcher` no cambian respecto
 * a la ejecución anterior, y vuelve a `intervalMs` (rápido) cuando cambian.
 * Esto reduce peticiones a `/api/readings/latest` y `/api/status` cuando el
 * tanque está estable, sin perder responsividad ante cambios reales.
 */
export function usePolling(
  fetcher,
  intervalMs = POLL_INTERVAL_MS,
  key = '',
  { adaptive = false, slowIntervalMs = SLOW_POLL_INTERVAL_MS, compare } = {},
) {
  const [state, setState] = useState({ data: undefined, error: null, loading: true })
  const fetcherRef = useRef(fetcher)
  fetcherRef.current = fetcher
  const controllerRef = useRef(null)
  const intervalRef = useRef(null)
  const lastDataRef = useRef(undefined)
  const currentIntervalRef = useRef(intervalMs)

  // Función de comparación por defecto: comparación superficial por referencia.
  const areEqual = useCallback(
    (a, b) => {
      if (compare) return compare(a, b)
      if (a === b) return true
      if (a == null || b == null) return a === b
      if (typeof a !== 'object' || typeof b !== 'object') return a === b
      const keysA = Object.keys(a)
      const keysB = Object.keys(b)
      if (keysA.length !== keysB.length) return false
      return keysA.every((k) => a[k] === b[k])
    },
    [compare],
  )

  const run = useCallback(async () => {
    controllerRef.current?.abort()
    const controller = new AbortController()
    controllerRef.current = controller
    try {
      const data = await fetcherRef.current(controller.signal)
      if (!controller.signal.aborted) {
        const previous = lastDataRef.current
        const changed = !areEqual(previous, data)
        lastDataRef.current = data
        setState({ data, error: null, loading: false })
        return changed
      }
    } catch (error) {
      if (error.name === 'AbortError' || controller.signal.aborted) return false
      // Se conservan los últimos datos válidos para no vaciar la pantalla.
      setState((prev) => ({ data: prev.data, error, loading: false }))
      return false
    }
    return false
  }, [areEqual])

  const schedule = useCallback(() => {
    if (intervalRef.current) {
      clearTimeout(intervalRef.current)
      intervalRef.current = null
    }
    intervalRef.current = setTimeout(() => {
      run().then((changed) => {
        if (adaptive) {
          // Espaciar si no hay cambios; volver al rápido si hay cambios.
          currentIntervalRef.current = changed ? intervalMs : slowIntervalMs
        }
        schedule()
      })
    }, currentIntervalRef.current)
  }, [run, adaptive, intervalMs, slowIntervalMs])

  useEffect(() => {
    setState((prev) => ({ ...prev, loading: true }))
    lastDataRef.current = undefined
    currentIntervalRef.current = intervalMs
    run()
    schedule()
    return () => {
      clearTimeout(intervalRef.current)
      controllerRef.current?.abort()
    }
  }, [run, schedule, key, intervalMs])

  return { ...state, refresh: run }
}