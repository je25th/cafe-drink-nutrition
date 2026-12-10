import { describe, expect, it } from 'vitest'
import { showValue } from './format'

describe('showValue', () => {
  it('shows a number as is', () => {
    expect(showValue(12)).toBe('12')
    expect(showValue(0.3)).toBe('0.3')
  })

  it('shows 0 as 0, not as unknown', () => {
    expect(showValue(0)).toBe('0')
  })

  it('shows null as -', () => {
    expect(showValue(null)).toBe('-')
  })
})
