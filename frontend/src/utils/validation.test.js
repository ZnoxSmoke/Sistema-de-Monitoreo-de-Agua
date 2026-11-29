import { describe, expect, it } from 'vitest'

import {
  capacityRangeText,
  cylinderVolumeL,
  toConfigPayload,
  validateConfig,
  volumeWarning,
} from './validation.js'

const valid = {
  capacity_l: '1000',
  diameter_m: '1.1',
  height_m: '1.05',
  raw_retention_days: '3',
  history_retention_weeks: '2',
}

describe('validateConfig', () => {
  it('acepta una configuración válida', () => {
    expect(validateConfig(valid)).toEqual({})
  })

  it.each(['450', '2500', '1234.5'])('acepta la capacidad límite %s L', (capacity) => {
    expect(validateConfig({ ...valid, capacity_l: capacity })).toEqual({})
  })

  it.each(['449', '449.9', '2500.1', '2501', '', 'abc'])('rechaza la capacidad %s', (capacity) => {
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
    expect(cylinderVolumeL(1.1, 1.05)).toBeCloseTo(997.8, 1)
    expect(volumeWarning(valid)).toBeNull()
  })

  it('advierte si difiere más de un 10 %', () => {
    expect(volumeWarning({ ...valid, capacity_l: '2000' })).toMatch(/10 %/)
  })
})

it('toConfigPayload convierte a números', () => {
  expect(toConfigPayload(valid)).toEqual({
    capacity_l: 1000,
    diameter_m: 1.1,
    height_m: 1.05,
    raw_retention_days: 3,
    history_retention_weeks: 2,
  })
})

describe('validateConfig con el perfil banco de pruebas', () => {
  const bench = { profile: 'banco', capacity_min_l: 0.5, capacity_max_l: 6 }
  const small = { ...valid, capacity_l: '6', diameter_m: '0.2', height_m: '0.19' }

  it.each(['0.5', '1.25', '6'])('acepta %s L', (capacity) => {
    expect(validateConfig({ ...small, capacity_l: capacity }, bench)).toEqual({})
  })

  it.each(['0.49', '6.01', '450'])('rechaza %s L', (capacity) => {
    expect(validateConfig({ ...small, capacity_l: capacity }, bench).capacity_l).toBe(
      'La capacidad debe estar entre 0.5 y 6 L',
    )
  })

  it('sin límites usa los del tinaco real', () => {
    expect(validateConfig(small)).toHaveProperty('capacity_l')
    expect(capacityRangeText()).toBe('Entre 450 y 2,500 L')
    expect(capacityRangeText(bench)).toBe('Entre 0.5 y 6 L')
  })
})
