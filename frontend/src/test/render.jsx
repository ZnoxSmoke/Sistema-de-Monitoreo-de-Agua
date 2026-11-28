import { render } from '@testing-library/react'
import { MemoryRouter } from 'react-router'

import App from '../App.jsx'

/** Renderiza la app completa en la ruta indicada. */
export function renderAt(path = '/') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  )
}

export const chartData = (element) => ({
  labels: JSON.parse(element.dataset.labels),
  datasets: JSON.parse(element.dataset.datasets),
  options: JSON.parse(element.dataset.options),
})
