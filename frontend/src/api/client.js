// Cliente HTTP de la API (contrato en AGENTS.md, sección 6).
// Todas las peticiones llevan `X-Client: web` para que la API no las confunda con
// las consultas del dispositivo (que actualizan `last_seen`).

const API_BASE = import.meta.env.VITE_API_URL || ''

export class ApiError extends Error {
  constructor(message, status, detail) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

function buildUrl(path, params) {
  const url = new URL(path, API_BASE || window.location.origin)
  for (const [key, value] of Object.entries(params ?? {})) {
    if (value !== undefined && value !== null) url.searchParams.set(key, value)
  }
  return url
}

async function request(path, { method = 'GET', body, params, signal } = {}) {
  let response
  try {
    response = await fetch(buildUrl(path, params), {
      method,
      signal,
      headers: {
        'X-Client': 'web',
        ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new ApiError('No se pudo conectar con la API', 0)
  }

  const data = await response.json().catch(() => null)
  if (!response.ok) {
    throw new ApiError(describeError(response.status, data), response.status, data?.detail)
  }
  return data
}

function describeError(status, data) {
  if (typeof data?.detail === 'string') return data.detail
  if (status === 422) return 'Los datos enviados no son válidos'
  if (status >= 500) return 'Error interno de la API'
  return `Error ${status}`
}

/** Devuelve `null` en lugar de lanzar error cuando el recurso no existe (404). */
async function orNull(promise) {
  try {
    return await promise
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null
    throw error
  }
}

export const api = {
  getConfig: (opts) => orNull(request('/api/config', opts)),
  getLimits: (opts) => request('/api/limits', opts),
  saveConfig: (config, opts) => request('/api/config', { ...opts, method: 'PUT', body: config }),
  getLatestReading: (opts) => orNull(request('/api/readings/latest', opts)),
  getReadings: ({ from, to } = {}, opts) =>
    request('/api/readings', { ...opts, params: { from, to } }),
  getStats: (opts) => orNull(request('/api/stats', opts)),
  getHistory: (opts) => request('/api/history', opts),
  getStatus: (opts) => request('/api/status', opts),
}
