import { expect, it } from 'vitest'

import { formatLiters } from './format.js'

it('usa 1 decimal en tinacos y 2 en recipientes pequeños', () => {
  expect(formatLiters(742.36)).toBe('742.4 L')
  expect(formatLiters(1250)).toBe('1,250 L')
  expect(formatLiters(2.346)).toBe('2.35 L')
  expect(formatLiters(0.5)).toBe('0.5 L')
  expect(formatLiters(null)).toBe('—')
})
