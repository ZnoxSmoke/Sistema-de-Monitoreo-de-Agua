import { describe, expect, it } from 'vitest'

import {
  capacityRangeText,
  cylinderVolumeL,
  toConfigPayload,
  validateConfig,
  volumeWarning,
} from './validation.js'

const valid = {
  capacity_l: '1.5',
  diameter_m: '0.2',
  height_m: '0.19',
  raw_retention_days: '3',
  history_retention_weeks: '2',
}

describe('validateConfig', () => {
  it('acepta una configuración válida', () => {
    expect(validateConfig(valid)).toEqual({})
  })

  it.each(['0.1', '2', '1.0'])('acepta la capacidad límite %s L', (capacity) => {
    expect(validateConfig({ ...valid, capacity_l: capacity })).toEqual({})
  })

  it.each(['0.09', '2.01', '3.0', '', 'abc'])('rechaza la capacidad %s', (capacity) => {
    expect(validateConfig({ ...valid, capacity_l: capacity })).toHaveProperty('capacity_l')
  })

  it.each(['0', '-1', ''])('rechaza diámetro y altura no positivos (%s)', (value) => {
    const errors = validateConfig({ ...valid, diameter_m: value, height_m: value })
    expect(errors).toHaveProperty('diameter_m')
    expect(errors).toHaveProperty('height_m')
  })

  it('rechaza opciones de retención no permitidas', () => {
    const errors = validateConfig({ ...valid, raw_retention_days: '4', history_retention_weeks: '6' })
    expect(errors).toHaveProperty('raw_retention_days')
    expect(errors).toHaveProperty('history_retention_weeks')
  })

  it('exige que los históricos duren más que los datos crudos', () => {
    const errors = validateConfig({ ...valid, raw_retention_days: '7', history_retention_weeks: '1' })
    expect(errors).toHaveProperty('history_retention_weeks')
  })
})

describe('volumeWarning', () => {
  it('no advierte si el volumen coincide (±10 %)', () => {
    // 0.08 m x 0.10 m ≈ 0.503 L, coincide con 0.5 L
    expect(cylinderVolumeL(0.08, 0.10)).toBeCloseTo(0.503, 1)
    expect(volumeWarning({ ...valid, capacity_l: '0.5', diameter_m: '0.08', height_m: '0.10' })).toBeNull()
  })

  it('advierte si difiere más de un 10 %', () => {
    expect(volumeWarning({ ...valid, capacity_l: '2.0' })).toMatch(/10 %/)
  })
})

it('toConfigPayload convierte a números', () => {
  expect(toConfigPayload(valid)).toEqual({
    capacity_l: 1.5,
    diameter_m: 0.2,
    height_m: 0.19,
    raw_retention_days: 3,
    history_retention_weeks: 2,
  })
})

describe('validateConfig con el perfil estándar', () => {
  const bench = { profile: 'banco', capacity_min_l: 0.1, capacity_max_l: 2 }
  const small = { ...valid, capacity_l: '1.5', diameter_m: '0.2', height_m: '0.19' }

  it.each(['0.1', '1.0', '2'])('acepta %s L', (capacity) => {
    expect(validateConfig({ ...small, capacity_l: capacity }, bench)).toEqual({})
  })

  it.each(['0.09', '2.01', '3.0'])('rechaza %s L', (capacity) => {
    expect(validateConfig({ ...small, capacity_l: capacity }, bench).capacity_l).toBe(
      'La capacidad debe estar entre 0.1 y 2 L',
    )
  })

  it('sin límites usa los del estándar', () => {
    const outOfRange = { ...small, capacity_l: '3.0' }
    expect(validateConfig(outOfRange)).toHaveProperty('capacity_l')
    expect(capacityRangeText()).toBe('Entre 0.1 y 2 L')
    expect(capacityRangeText(bench)).toBe('Entre 0.1 y 2 L')
  })
})
