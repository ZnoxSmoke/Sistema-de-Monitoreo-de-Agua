// Servidor de mocks (msw) con las respuestas ficticias por defecto.
import { http, HttpResponse } from 'msw'
import { setupServer } from 'msw/node'

import {
  configFixture,
  historyFixture,
  latestFixture,
  limitsStandard,
  readingsFixture,
  statsFixture,
  statusOnline,
} from './fixtures.js'

export const handlers = [
  http.get('/api/config', () => HttpResponse.json(configFixture)),
  http.get('/api/limits', () => HttpResponse.json(limitsStandard)),
  http.put('/api/config', async ({ request }) => {
    const body = await request.json()
    return HttpResponse.json({
      ...body,
      version: configFixture.version + 1,
      updated_at: '2026-01-10T12:00:00Z',
      computed_volume_l: 5.97,
      warning: null,
    })
  }),
  http.get('/api/readings/latest', () => HttpResponse.json(latestFixture)),
  http.get('/api/readings', () => HttpResponse.json(readingsFixture)),
  http.get('/api/stats', () => HttpResponse.json(statsFixture)),
  http.get('/api/history', () => HttpResponse.json(historyFixture)),
  http.get('/api/status', () => HttpResponse.json(statusOnline)),
]

export const server = setupServer(...handlers)

export const notFound = () => HttpResponse.json({ detail: 'No encontrado' }, { status: 404 })
