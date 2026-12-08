import { useCallback, useState } from 'react'
import { Link } from 'react-router'

import { api } from '../api/client.js'
import Banner from '../components/Banner.jsx'
import ConnectionBadge from '../components/ConnectionBadge.jsx'
import HistogramChart from '../components/HistogramChart.jsx'
import LevelChart from '../components/LevelChart.jsx'
import StateMessage from '../components/StateMessage.jsx'
import StatsTable from '../components/StatsTable.jsx'
import TankIllustration from '../components/TankIllustration.jsx'
import { POLL_INTERVAL_MS, usePolling } from '../hooks/usePolling.js'
import { formatAgo, formatDateTime } from '../utils/format.js'

const SLOW_POLL_MS = 60_000
const HOUR = 3_600_000
const RANGES = [
  { key: '1h', label: '1 h', ms: HOUR },
  { key: '6h', label: '6 h', ms: 6 * HOUR },
  { key: '24h', label: '24 h', ms: 24 * HOUR },
]

export default function Dashboard() {
  const [rangeKey, setRangeKey] = useState('6h')
  const range = RANGES.find((r) => r.key === rangeKey)

  const config = usePolling((signal) => api.getConfig({ signal }), SLOW_POLL_MS)
  const latest = usePolling(
    (signal) => api.getLatestReading({ signal }),
    POLL_INTERVAL_MS,
    'latest',
    { adaptive: true },
  )
  const status = usePolling((signal) => api.getStatus({ signal }))
  const stats = usePolling((signal) => api.getStats({ signal }))
  const history = usePolling((signal) => api.getHistory({ signal }), SLOW_POLL_MS)
  const fetchReadings = useCallback(
    async (signal) => {
      const now = Date.now()
      const from = now - range.ms
      const rows = await api.getReadings(
        { from: new Date(from).toISOString(), to: new Date(now).toISOString() },
        { signal },
      )
      return { rows, from, now }
    },
    [range.ms],
  )
  const readings = usePolling(fetchReadings, POLL_INTERVAL_MS, rangeKey)

  if (config.data === undefined) {
    if (config.error) {
      return (
        <section className="page">
          <StateMessage kind="error" title="No se pudo conectar con la API">
            <p>{config.error.message}. Se reintentará automáticamente.</p>
            <button type="button" className="button" onClick={config.refresh}>
              Reintentar ahora
            </button>
          </StateMessage>
        </section>
      )
    }
    return (
      <section className="page">
        <StateMessage kind="loading" title="Cargando datos…" />
      </section>
    )
  }

  if (config.data === null) {
    return (
      <section className="page">
        <StateMessage title="El contenedor aún no está configurado">
          <p>Define la capacidad y las medidas para empezar a monitorear.</p>
          <Link className="button primary" to="/setup">
            Ir a configuración
          </Link>
        </StateMessage>
      </section>
    )
  }

  const capacity = latest.data?.capacity_l ?? config.data.capacity_l
  const offline = status.data && !status.data.online
  const updateError = [latest, status, stats, history, readings].find((s) => s.error)?.error

  return (
    <section className="page">
      <header className="page-header">
        <div>
          <h1>Nivel del agua</h1>
          <p>
            Última lectura:{' '}
            {latest.data ? (
              <time dateTime={latest.data.created_at}>
                {formatDateTime(latest.data.created_at)}
              </time>
            ) : (
              'sin lecturas'
            )}
          </p>
        </div>
        <ConnectionBadge status={status.data} error={status.error} />
      </header>

      {offline && (
        <Banner kind="warn">
          El dispositivo no se comunica con la API desde{' '}
          {status.data.last_seen ? formatAgo(status.data.last_seen) : 'nunca'}. Los datos
          mostrados pueden no estar actualizados.
        </Banner>
      )}
      {updateError && (
        <Banner kind="error">
          No se pudieron actualizar algunos datos: {updateError.message}. Reintentando cada 10 s.
        </Banner>
      )}

      <div className="grid">
        <article className="card span-4">
          <div className="card-header">
            <h2 className="card-title">Nivel actual</h2>
          </div>
          {latest.data === undefined ? (
            <StateMessage kind="loading" title="Cargando nivel…" />
          ) : latest.data === null ? (
            <StateMessage title="Aún no hay lecturas">
              El dispositivo envía una lectura en cuanto detecta el nivel.
            </StateMessage>
          ) : (
            <>
              <TankIllustration
                percentage={latest.data.percentage}
                liters={latest.data.liters}
                capacity={capacity}
              />
              <p className="meta">
                Registrada {formatAgo(latest.data.created_at)}. El dispositivo solo envía
                lecturas cuando el nivel cambia de forma apreciable.
              </p>
            </>
          )}
        </article>

        <article className="card span-8">
          <div className="card-header">
            <div>
              <h2 className="card-title">Capacidad vs. tiempo</h2>
              <p className="card-subtitle">Litros restantes, actualizado cada 10 s</p>
            </div>
            <div className="segmented" role="group" aria-label="Rango de tiempo">
              {RANGES.map((r) => (
                <button
                  key={r.key}
                  type="button"
                  aria-pressed={r.key === rangeKey}
                  onClick={() => setRangeKey(r.key)}
                >
                  {r.label}
                </button>
              ))}
            </div>
          </div>
          {readings.data === undefined ? (
            <StateMessage kind="loading" title="Cargando lecturas…" />
          ) : (
            <LevelChart
              readings={readings.data.rows}
              capacity={capacity}
              from={readings.data.from}
              now={readings.data.now}
            />
          )}
        </article>

        <article className="card span-6">
          <div className="card-header">
            <div>
              <h2 className="card-title">Estadísticas del periodo</h2>
              <p className="card-subtitle">Ponderadas por tiempo</p>
            </div>
          </div>
          {stats.data === undefined ? (
            <StateMessage kind="loading" title="Cargando estadísticas…" />
          ) : (
            <StatsTable stats={stats.data} />
          )}
        </article>

        <article className="card span-6">
          <div className="card-header">
            <div>
              <h2 className="card-title">Histórico de consumo</h2>
              <p className="card-subtitle">
                Promedio por periodo de {config.data.raw_retention_days} días
              </p>
            </div>
          </div>
          {history.data === undefined ? (
            <StateMessage kind="loading" title="Cargando histórico…" />
          ) : (
            <HistogramChart history={history.data} capacity={capacity} />
          )}
        </article>
      </div>
    </section>
  )
}
