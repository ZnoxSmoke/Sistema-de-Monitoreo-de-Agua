import { formatDateTime, formatLiters } from '../utils/format.js'
import StateMessage from './StateMessage.jsx'

const ROWS = [
  { key: 'avg', label: 'Promedio' },
  { key: 'std_dev', label: 'Desviación estándar' },
  { key: 'max', label: 'Máximo' },
  { key: 'min', label: 'Mínimo' },
]

/** Estadísticas del periodo vigente (ponderadas por tiempo, en litros restantes). */
export default function StatsTable({ stats }) {
  if (!stats || stats.avg === null) {
    return <StateMessage title="Sin datos en el periodo actual" />
  }
  return (
    <>
      <table className="stats-table">
        <caption className="visually-hidden">Estadísticas del periodo vigente</caption>
        <tbody>
          {ROWS.map(({ key, label }) => (
            <tr key={key}>
              <th scope="row">{label}</th>
              <td>{formatLiters(stats[key])}</td>
            </tr>
          ))}
          <tr>
            <th scope="row">Lecturas registradas</th>
            <td>{stats.samples}</td>
          </tr>
        </tbody>
      </table>
      <p className="meta">
        Periodo en curso desde {formatDateTime(stats.period_start)} · se archivará en el
        histórico el {formatDateTime(stats.scheduled_end)}
      </p>
    </>
  )
}
