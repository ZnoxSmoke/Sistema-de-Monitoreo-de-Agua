import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { notFound, server } from '../test/server.js'
import { ApiError, api } from './client.js'

describe('cliente de la API', () => {
  it('envía X-Client: web para no contar como el dispositivo', async () => {
    let header
    server.use(
      http.get('/api/status', ({ request }) => {
        header = request.headers.get('X-Client')
        return HttpResponse.json({ online: true, last_seen: null })
      }),
    )
    await api.getStatus()
    expect(header).toBe('web')
  })

  it('devuelve null cuando no hay configuración o lecturas (404)', async () => {
    server.use(http.get('/api/config', notFound), http.get('/api/readings/latest', notFound))
    expect(await api.getConfig()).toBeNull()
    expect(await api.getLatestReading()).toBeNull()
  })

  it('pasa el rango como parámetros from/to', async () => {
    let url
    server.use(
      http.get('/api/readings', ({ request }) => {
        url = new URL(request.url)
        return HttpResponse.json([])
      }),
    )
    await api.getReadings({ from: '2026-01-10T00:00:00Z', to: '2026-01-10T12:00:00Z' })
    expect(url.searchParams.get('from')).toBe('2026-01-10T00:00:00Z')
    expect(url.searchParams.get('to')).toBe('2026-01-10T12:00:00Z')
  })

  it('convierte errores de red en ApiError con status 0', async () => {
    server.use(http.get('/api/status', () => HttpResponse.error()))
    await expect(api.getStatus()).rejects.toMatchObject({ name: 'ApiError', status: 0 })
  })

  it('expone el detalle de errores 422', async () => {
    const detail = [{ loc: ['body', 'capacity_l'], msg: 'La capacidad debe estar entre 0.1 y 2 L' }]
    server.use(http.put('/api/config', () => HttpResponse.json({ detail }, { status: 422 })))
    const error = await api.saveConfig({}).catch((e) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(422)
    expect(error.detail).toEqual(detail)
  })
})
