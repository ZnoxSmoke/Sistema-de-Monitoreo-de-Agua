// Respuestas FICTICIAS de la API (sección 6 de AGENTS.md). Solo para pruebas.

export const NOW = new Date('2026-01-10T12:00:00Z').getTime()

export const configFixture = {
  capacity_l: 1000,
  diameter_m: 1.1,
  height_m: 1.05,
  raw_retention_days: 3,
  history_retention_weeks: 2,
  version: 3,
  updated_at: '2026-01-09T08:00:00Z',
}

export const latestFixture = {
  id: 42,
  liters: 725,
  created_at: '2026-01-10T11:58:00Z',
  capacity_l: 1000,
  percentage: 72.5,
}

export const readingsFixture = [
  { id: 40, liters: 760, created_at: '2026-01-10T10:00:00Z' },
  { id: 41, liters: 740, created_at: '2026-01-10T11:00:00Z' },
  { id: 42, liters: 725, created_at: '2026-01-10T11:58:00Z' },
]

export const statsFixture = {
  period_start: '2026-01-10T00:00:00Z',
  period_end: '2026-01-10T12:00:00Z',
  scheduled_end: '2026-01-13T00:00:00Z',
  avg: 745.2,
  std_dev: 12.4,
  max: 760,
  min: 725,
  samples: 3,
}

export const historyFixture = [
  {
    period_start: '2026-01-04T00:00:00Z',
    period_end: '2026-01-07T00:00:00Z',
    avg: 810.5,
    std_dev: 40.1,
    max: 900,
    min: 700,
    samples: 120,
  },
  {
    period_start: '2026-01-07T00:00:00Z',
    period_end: '2026-01-10T00:00:00Z',
    avg: 702.3,
    std_dev: 55.8,
    max: 880,
    min: 610,
    samples: 140,
  },
]

export const statusOnline = { online: true, last_seen: '2026-01-10T11:59:55Z' }
export const statusOffline = { online: false, last_seen: '2026-01-10T11:40:00Z' }

export const limitsReal = { profile: 'real', capacity_min_l: 450, capacity_max_l: 2500 }
export const limitsBench = { profile: 'banco', capacity_min_l: 0.5, capacity_max_l: 6 }
