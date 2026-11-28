import '@testing-library/jest-dom/vitest'

import { cleanup } from '@testing-library/react'
import { afterAll, afterEach, beforeAll, vi } from 'vitest'

import { server } from './server.js'

// jsdom no implementa <canvas>: se sustituyen los componentes de react-chartjs-2 por
// un stub que expone los datos recibidos, para verificar qué se grafica.
vi.mock('react-chartjs-2', () => {
  const stub = (type) =>
    function ChartStub({ data, options }) {
      return (
        <div
          data-testid={`chart-${type}`}
          data-labels={JSON.stringify(data.labels ?? [])}
          data-datasets={JSON.stringify(data.datasets)}
          data-options={JSON.stringify(options)}
        />
      )
    }
  return { Line: stub('line'), Bar: stub('bar') }
})

beforeAll(() => server.listen({ onUnhandledRequest: 'error' }))
afterEach(() => {
  cleanup()
  server.resetHandlers()
})
afterAll(() => server.close())
