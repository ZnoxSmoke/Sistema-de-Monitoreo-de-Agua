import { formatAgo } from '../utils/format.js'

/** Estado de conexión del dispositivo según `GET /api/status`. */
export default function ConnectionBadge({ status, error }) {
  let kind = 'unknown'
  let text = 'Estado desconocido'
  if (!error && status) {
    kind = status.online ? 'online' : 'offline'
    text = status.online ? 'Dispositivo conectado' : 'Dispositivo desconectado'
  }
  const title = status?.last_seen
    ? `Última comunicación: ${formatAgo(status.last_seen)}`
    : 'Sin comunicación registrada'

  return (
    <span className={`badge ${kind}`} title={title} data-testid="connection-badge">
      <span className="badge-dot" aria-hidden="true" />
      <span className="badge-text">{text}</span>
    </span>
  )
}
