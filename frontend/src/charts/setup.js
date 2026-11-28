// Registro de Chart.js: solo los módulos que usan LevelChart y HistogramChart.
import {
  BarElement,
  CategoryScale,
  Chart,
  Filler,
  LinearScale,
  LineElement,
  PointElement,
  Tooltip,
} from 'chart.js'

Chart.register(LineElement, PointElement, BarElement, LinearScale, CategoryScale, Filler, Tooltip)

/** Lee un token de color de `styles/tokens.css` para usarlo en las gráficas. */
export function cssVar(name) {
  if (typeof window === 'undefined') return undefined
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim()
  return value || undefined
}

/** Aplica transparencia a un color hexadecimal (#rrggbb). */
export function withAlpha(hex, alpha) {
  if (!hex || !/^#[0-9a-f]{6}$/i.test(hex)) return hex
  const n = Number.parseInt(hex.slice(1), 16)
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${alpha})`
}

/** Colores comunes de las gráficas, tomados de los tokens CSS. */
export function chartTheme() {
  return {
    text: cssVar('--text-dim'),
    grid: withAlpha(cssVar('--border'), 0.5),
    blue: cssVar('--blue'),
    purple: cssVar('--purple'),
    panel: cssVar('--bg-raised'),
    border: cssVar('--border'),
    fg: cssVar('--text'),
  }
}

export function baseTooltip(theme) {
  return {
    backgroundColor: theme.panel,
    borderColor: theme.border,
    borderWidth: 1,
    titleColor: theme.fg,
    bodyColor: theme.fg,
    padding: 10,
    displayColors: false,
  }
}
