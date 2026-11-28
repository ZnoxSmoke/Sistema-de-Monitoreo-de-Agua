import { useId } from 'react'

import { formatLiters, formatPercent } from '../utils/format.js'
import { levelState } from '../utils/level.js'

// Geometría del dibujo (unidades del viewBox).
const BODY = { x: 6, y: 22, width: 88, height: 146 }
const TICKS = [25, 50, 75]

/** Ilustración del contenedor con relleno proporcional al porcentaje. */
export default function TankIllustration({ percentage, liters, capacity }) {
  const id = useId()
  const pct = Math.min(Math.max(percentage ?? 0, 0), 100)
  const state = levelState(percentage)
  const waterHeight = (BODY.height * pct) / 100
  const waterY = BODY.y + BODY.height - waterHeight

  return (
    <div className="tank">
      <svg
        viewBox="0 0 120 180"
        role="img"
        aria-label={`Contenedor al ${formatPercent(percentage)}`}
      >
        <defs>
          <linearGradient id={`${id}-water`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" style={{ stopColor: 'var(--water-top)', stopOpacity: 0.85 }} />
            <stop offset="100%" style={{ stopColor: 'var(--water-bottom)', stopOpacity: 0.55 }} />
          </linearGradient>
          <clipPath id={`${id}-clip`}>
            <rect {...BODY} rx="10" />
          </clipPath>
        </defs>

        {/* Tapa */}
        <rect x="30" y="8" width="40" height="10" rx="3" style={{ fill: 'var(--bg-raised)' }} />
        {/* Cuerpo */}
        <rect {...BODY} rx="10" style={{ fill: 'var(--bg)' }} />
        <g clipPath={`url(#${id}-clip)`}>
          <rect
            className="tank-water"
            data-testid="tank-water"
            x={BODY.x}
            y={waterY}
            width={BODY.width}
            height={waterHeight}
            fill={`url(#${id}-water)`}
          />
        </g>
        {TICKS.map((tick) => {
          const y = BODY.y + BODY.height - (BODY.height * tick) / 100
          return (
            <g key={tick} style={{ stroke: 'var(--border)' }}>
              <line x1={BODY.x + BODY.width} x2={BODY.x + BODY.width + 6} y1={y} y2={y} />
              <text
                x={BODY.x + BODY.width + 9}
                y={y + 3}
                textAnchor="start"
                fontSize="8"
                style={{ fill: 'var(--text-dim)', stroke: 'none' }}
              >
                {tick}
              </text>
            </g>
          )
        })}
        <rect
          {...BODY}
          rx="10"
          fill="none"
          strokeWidth="2"
          style={{ stroke: 'var(--border)' }}
        />
      </svg>

      <div className="tank-info">
        <span className="tank-percent" data-testid="tank-percent">
          {formatPercent(percentage)}
        </span>
        <span className="tank-liters">
          {formatLiters(liters)} de {formatLiters(capacity)}
        </span>
        <span className="level-label" style={{ '--level-color': state.color }}>
          {state.label}
        </span>
      </div>
    </div>
  )
}
