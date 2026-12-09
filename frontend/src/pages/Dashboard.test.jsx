import { screen, within } from '@testing-library/react'
import { delay, http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { historyFixture, readingsFixture, statusOffline } from '../test/fixtures.js'
import { chartData, renderAt } from '../test/render.jsx'
import { notFound, server } from '../test/server.js'

describe('dashboard', () => {
  it('muestra el estado de carga', () => {
    server.use(http.get('/api/config', () => delay('infinite')))
    renderAt('/')
    expect(screen.getByText('Cargando datos…')).toBeInTheDocument()
  })

  it('muestra error si la API no responde', async () => {
    server.use(http.get('/api/config', () => HttpResponse.error()))
    renderAt('/')
    expect(await screen.findByText('No se pudo conectar con la API')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Reintentar ahora' })).toBeInTheDocument()
  })

  it('invita a configurar si no hay configuración', async () => {
    server.use(http.get('/api/config', notFound))
    renderAt('/')
    expect(await screen.findByText('El contenedor aún no está configurado')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ir a configuración' })).toHaveAttribute('href', '/setup')
  })

  it('muestra el estado sin datos', async () => {
    server.use(
      http.get('/api/readings/latest', notFound),
      http.get('/api/readings', () => HttpResponse.json([])),
      http.get('/api/history', () => HttpResponse.json([])),
      http.get('/api/stats', () =>
        HttpResponse.json({
          period_start: '2026-01-10T00:00:00Z',
          period_end: '2026-01-10T12:00:00Z',
          scheduled_end: '2026-01-13T00:00:00Z',
          avg: null,
          std_dev: null,
          max: null,
          min: null,
          samples: 0,
        }),
      ),
    )
    renderAt('/')
    expect(await screen.findByText('Aún no hay lecturas')).toBeInTheDocument()
    expect(await screen.findByText('Sin lecturas en este rango')).toBeInTheDocument()
    expect(screen.getByText('Sin datos en el periodo actual')).toBeInTheDocument()
    expect(screen.getByText('Aún no hay periodos archivados')).toBeInTheDocument()
  })

  it('avisa cuando el dispositivo está desconectado', async () => {
    server.use(http.get('/api/status', () => HttpResponse.json(statusOffline)))
    renderAt('/')
    expect(await screen.findByText('Dispositivo desconectado')).toBeInTheDocument()
    expect(screen.getByText(/no se comunica con la API/)).toBeInTheDocument()
    // Los últimos datos se siguen mostrando.
    expect(await screen.findByTestId('tank-percent')).toHaveTextContent('82.3 %')
  })

  it('muestra nivel, estadísticas y gráficas con datos ficticios', async () => {
    renderAt('/')
    expect(await screen.findByTestId('tank-percent')).toHaveTextContent('82.3 %')
    expect(screen.getByRole('img', { name: 'Contenedor al 82.3 %' })).toBeInTheDocument()
    expect(screen.getByText('Nivel adecuado')).toBeInTheDocument()
    expect(await screen.findByText('Dispositivo conectado')).toBeInTheDocument()

    const table = await screen.findByRole('table')
    expect(within(table).getByRole('row', { name: /Promedio/ })).toHaveTextContent('1.29 L')
    expect(within(table).getByRole('row', { name: /Máximo/ })).toHaveTextContent('1.35 L')

    const line = chartData(await screen.findByTestId('chart-line'))
    expect(line.datasets[0].stepped).toBe('before')
    // Las lecturas + el último valor extendido hasta "ahora".
    expect(line.datasets[0].data).toHaveLength(readingsFixture.length + 1)
    expect(line.datasets[0].data.at(-1).y).toBe(readingsFixture.at(-1).liters)

    const bar = chartData(await screen.findByTestId('chart-bar'))
    expect(bar.datasets[0].data).toEqual(historyFixture.map((p) => p.avg))
    expect(bar.labels).toHaveLength(historyFixture.length)
  })
})
