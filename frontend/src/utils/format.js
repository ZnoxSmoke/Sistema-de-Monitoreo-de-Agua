// Formato de números y fechas para la interfaz (zona horaria local del navegador).

const LOCALE = 'es-MX'

const litersFormat = new Intl.NumberFormat(LOCALE, { maximumFractionDigits: 1 })
const percentFormat = new Intl.NumberFormat(LOCALE, { maximumFractionDigits: 1 })
const dateTimeFormat = new Intl.DateTimeFormat(LOCALE, { dateStyle: 'medium', timeStyle: 'short' })
const timeFormat = new Intl.DateTimeFormat(LOCALE, { hour: '2-digit', minute: '2-digit' })
const dateFormat = new Intl.DateTimeFormat(LOCALE, { day: 'numeric', month: 'short' })

export const formatLiters = (value) =>
  value === null || value === undefined ? '—' : `${litersFormat.format(value)} L`

export const formatPercent = (value) =>
  value === null || value === undefined ? '—' : `${percentFormat.format(value)} %`

export const formatDateTime = (iso) => (iso ? dateTimeFormat.format(new Date(iso)) : '—')

export const formatTime = (value) => timeFormat.format(new Date(value))

export const formatDate = (value) => dateFormat.format(new Date(value))

/** Texto relativo breve: "hace 5 s", "hace 3 min", "hace 2 h", "hace 4 d". */
export function formatAgo(iso, now = Date.now()) {
  if (!iso) return 'nunca'
  const seconds = Math.max(0, Math.round((now - new Date(iso).getTime()) / 1000))
  if (seconds < 60) return `hace ${seconds} s`
  const minutes = Math.round(seconds / 60)
  if (minutes < 60) return `hace ${minutes} min`
  const hours = Math.round(minutes / 60)
  if (hours < 48) return `hace ${hours} h`
  return `hace ${Math.round(hours / 24)} d`
}
