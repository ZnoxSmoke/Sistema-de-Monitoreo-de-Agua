import { Bar } from 'react-chartjs-2'

import { baseTooltip, chartTheme, withAlpha } from '../charts/setup.js'
import { formatDate, formatLiters } from '../utils/format.js'
import StateMessage from './StateMessage.jsx'

/** Histograma: cada barra es el promedio (ponderado por tiempo) de un periodo archivado. */
export default function HistogramChart({ history, capacity }) {
  const theme = chartTheme()

  if (!history || history.length === 0) {
    return (
      <StateMessage title="Aún no hay periodos archivados">
        Las barras aparecen al cerrarse cada periodo configurado.
      </StateMessage>
    )
  }

  const labels = history.map((p) => `${formatDate(p.period_start)} – ${formatDate(p.period_end)}`)
  const data = {
    labels,
    datasets: [
      {
        label: 'Promedio del periodo',
        data: history.map((p) => p.avg),
        backgroundColor: withAlpha(theme.purple, 0.35),
        hoverBackgroundColor: withAlpha(theme.purple, 0.55),
        borderColor: theme.purple,
        borderWidth: 1,
        borderRadius: 4,
        maxBarThickness: 56,
      },
    ],
  }

  const options = {
    responsive: true,
    maintainAspectRatio: false,
    scales: {
      x: { ticks: { color: theme.text }, grid: { display: false } },
      y: {
        min: 0,
        max: capacity ?? undefined,
        ticks: { color: theme.text, includeBounds: false, callback: (value) => `${value} L` },
        grid: { color: theme.grid },
      },
    },
    plugins: {
      legend: { display: false },
      tooltip: {
        ...baseTooltip(theme),
        callbacks: {
          label: (item) => {
            const p = history[item.dataIndex]
            return [
              `Promedio: ${formatLiters(p.avg)}`,
              `Desv. estándar: ${formatLiters(p.std_dev)}`,
              `Máx.: ${formatLiters(p.max)} · Mín.: ${formatLiters(p.min)}`,
            ]
          },
        },
      },
    },
  }

  return (
    <div className="chart-box">
      <Bar data={data} options={options} aria-label="Histograma de promedios por periodo" role="img" />
    </div>
  )
}
