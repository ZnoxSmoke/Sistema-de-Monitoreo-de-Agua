import { useMemo } from 'react'
import { Line } from 'react-chartjs-2'

import { baseTooltip, chartTheme, withAlpha } from '../charts/setup.js'
import { formatDateTime, formatLiters, formatTime } from '../utils/format.js'
import StateMessage from './StateMessage.jsx'

/**
 * Litros restantes vs. tiempo como línea escalonada: cada lectura se mantiene
 * vigente hasta la siguiente (el dispositivo solo envía cambios).
 */
export default function LevelChart({ readings, capacity, from, now }) {
  const theme = chartTheme()

  const points = useMemo(() => {
    const data = (readings ?? []).map((r) => ({ x: new Date(r.created_at).getTime(), y: r.liters }))
    const last = data.at(-1)
    // Extiende el último valor hasta "ahora" porque sigue vigente.
    if (last && now > last.x) data.push({ x: now, y: last.y })
    return data
  }, [readings, now])

  if (points.length === 0) {
    return <StateMessage title="Sin lecturas en este rango" />
  }

  const data = {
    datasets: [
      {
        label: 'Litros restantes',
        data: points,
        // 'before': la línea avanza horizontal con el valor previo y cambia en el
        // momento de la nueva lectura.
        stepped: 'before',
        borderColor: theme.blue,
        backgroundColor: withAlpha(theme.blue, 0.12),
        borderWidth: 2,
        fill: 'origin',
        pointRadius: 0,
        pointHoverRadius: 4,
        pointHitRadius: 8,
      },
    ],
  }

  const options = {
    responsive: true,
    maintainAspectRatio: false,
    animation: false,
    parsing: false,
    interaction: { mode: 'nearest', axis: 'x', intersect: false },
    scales: {
      x: {
        type: 'linear',
        min: from,
        max: now,
        ticks: { color: theme.text, maxTicksLimit: 8, callback: (value) => formatTime(value) },
        grid: { color: theme.grid },
      },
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
          title: (items) => formatDateTime(items[0].parsed.x),
          label: (item) => formatLiters(item.parsed.y),
        },
      },
    },
  }

  return (
    <div className="chart-box">
      <Line data={data} options={options} aria-label="Gráfica de litros restantes en el tiempo" role="img" />
    </div>
  )
}
