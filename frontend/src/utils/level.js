// Clasificación del nivel para la ilustración (se muestra con color Y con texto).

export function levelState(percentage) {
  if (percentage === null || percentage === undefined) {
    return { key: 'unknown', label: 'Sin datos', color: 'var(--text-dim)' }
  }
  if (percentage < 20) return { key: 'danger', label: 'Nivel bajo', color: 'var(--danger)' }
  if (percentage < 50) return { key: 'warn', label: 'Nivel medio', color: 'var(--warn)' }
  return { key: 'ok', label: 'Nivel adecuado', color: 'var(--ok)' }
}
