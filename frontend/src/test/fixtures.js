// Respuestas FICTICIAS de la API (sección 6 de AGENTS.md). Solo para pruebas.

export const NOW = new Date('2026-01-10T12:00:00Z').getTime()

export const configFixture = {
  capacity_l: 1.5,
  diameter_m: 0.2,
  height_m: 0.19,
  raw_retention_days: 3,
  history_retention_weeks: 2,
  version: 3,
  updated_at: '2026-01-09T08:00:00Z',
}

export const latestFixture = {
  id: 42,
  liters: 1.234,
  created_at: '2026-01-10T11:58:00Z',
  capacity_l: 1.5,
  percentage: 82.27,
}

export const readingsFixture = [
  { id: 40, liters: 1.35, created_at: '2026-01-10T10:00:00Z' },
  { id: 41, liters: 1.29, created_at: '2026-01-10T11:00:00Z' },
  { id: 42, liters: 1.234, created_at: '2026-01-10T11:58:00Z' },
]

export const statsFixture = {
  period_start: '2026-01-10T00:00:00Z',
  period_end: '2026-01-10T12:00:00Z',
  scheduled_end: '2026-01-13T00:00:00Z',
  avg: 1.29,
  std_dev: 0.05,
  max: 1.35,
  min: 1.234,
  samples: 3,
}

export const historyFixture = [
  {
    period_start: '2026-01-04T00:00:00Z',
    period_end: '2026-01-07T00:00:00Z',
    avg: 1.18,
    std_dev: 0.21,
    max: 1.5,
    min: 0.7,
    samples: 120,
  },
  {
    period_start: '2026-01-07T00:00:00Z',
    period_end: '2026-01-10T00:00:00Z',
    avg: 1.02,
    std_dev: 0.34,
    max: 1.45,
    min: 0.61,
    samples: 140,
  },
]

export const statusOnline = { online: true, last_seen: '2026-01-10T11:59:55Z' }
export const statusOffline = { online: false, last_seen: '2026-01-10T11:40:00Z' }

export const limitsStandard = { profile: 'banco', capacity_min_l: 0.1, capacity_max_l: 2 }
