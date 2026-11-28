import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { historyFixture, NOW, readingsFixture } from '../test/fixtures.js'
import { chartData } from '../test/render.jsx'
import HistogramChart from './HistogramChart.jsx'
import LevelChart from './LevelChart.jsx'
import TankIllustration from './TankIllustration.jsx'

describe('LevelChart', () => {
  it('dibuja una línea escalonada hasta "ahora" con escala 0–capacidad', () => {
    render(
      <LevelChart readings={readingsFixture} capacity={1000} from={NOW - 6 * 3600e3} now={NOW} />,
    )
    const { datasets, options } = chartData(screen.getByTestId('chart-line'))
    const points = datasets[0].data
    expect(datasets[0].stepped).toBe('before')
    expect(points[0]).toEqual({ x: Date.parse(readingsFixture[0].created_at), y: 760 })
    expect(points.at(-1)).toEqual({ x: NOW, y: 725 })
    expect(options.scales.y).toMatchObject({ min: 0, max: 1000 })
  })

  it('muestra estado vacío sin lecturas', () => {
    render(<LevelChart readings={[]} capacity={1000} from={0} now={NOW} />)
    expect(screen.getByText('Sin lecturas en este rango')).toBeInTheDocument()
  })
})

describe('HistogramChart', () => {
  it('una barra por periodo con su promedio', () => {
    render(<HistogramChart history={historyFixture} capacity={1000} />)
    const { labels, datasets } = chartData(screen.getByTestId('chart-bar'))
    expect(labels).toHaveLength(2)
    expect(datasets[0].data).toEqual([810.5, 702.3])
  })
})

describe('TankIllustration', () => {
  it.each([
    [10, 'Nivel bajo'],
    [35, 'Nivel medio'],
    [80, 'Nivel adecuado'],
  ])('al %s %% indica "%s" con texto (no solo color)', (pct, label) => {
    render(<TankIllustration percentage={pct} liters={pct * 10} capacity={1000} />)
    expect(screen.getByText(label)).toBeInTheDocument()
  })

  it('el relleno es proporcional al porcentaje', () => {
    render(<TankIllustration percentage={50} liters={500} capacity={1000} />)
    expect(screen.getByTestId('tank-water')).toHaveAttribute('height', '73')
  })
})
