import { describe, expect, it } from 'vitest'
import {
  brandLabel,
  isOnSale,
  readDrinksFile,
  sizeText,
  tempLabel,
  type DrinkRecord,
} from './drinks'

const DRINK: DrinkRecord = {
  id: 'paik-고구마라떼-hot',
  code: '고구마라떼(HOT)',
  brand: 'paik',
  name: '고구마라떼',
  category: '음료',
  temp: 'hot',
  size_label: null,
  size_ml: 510,
  kcal: 565.9,
  sugar_g: 86.7,
  carbs_g: 104.3,
  protein_g: 11.8,
  fat_g: null,
  sat_fat_g: 6.9,
  sodium_mg: 134.4,
  caffeine_mg: 0,
  source_url: 'https://paikdabang.com/menu/menu_drink/',
  first_seen: '2026-11-27',
  last_seen: '2026-12-03',
}

describe('isOnSale', () => {
  it('is on sale when last seen in the brand latest fetch', () => {
    expect(isOnSale(DRINK, { paik: '2026-12-03' })).toBe(true)
  })

  it('is off sale when last seen in an older fetch', () => {
    expect(isOnSale(DRINK, { paik: '2026-12-10' })).toBe(false)
  })

  it('counts as on sale when the brand has no fetch date', () => {
    expect(isOnSale(DRINK, { starbucks: '2026-12-10' })).toBe(true)
  })
})

describe('readDrinksFile', () => {
  it('accepts a valid file', () => {
    const data = { version: '2026-12-08', fetched: { paik: '2026-12-03' }, drinks: [DRINK] }
    expect(readDrinksFile(data)).toEqual(data)
  })

  it('accepts a file with no drinks', () => {
    expect(readDrinksFile({ version: '2026-12-08', fetched: {}, drinks: [] }).drinks).toEqual([])
  })

  it('throws on a missing drinks list', () => {
    expect(() => readDrinksFile({ version: '2026-12-08', fetched: {} })).toThrow('drinks list')
  })

  it('throws on a missing version or fetched dates', () => {
    expect(() => readDrinksFile({ fetched: {}, drinks: [] })).toThrow('version')
    expect(() => readDrinksFile({ version: '2026-12-08', drinks: [] })).toThrow('fetched')
  })

  it('throws on input that is not an object', () => {
    expect(() => readDrinksFile(null)).toThrow('not an object')
    expect(() => readDrinksFile('<!doctype html>')).toThrow('not an object')
  })
})

describe('brandLabel', () => {
  it('shows the Korean brand name', () => {
    expect(brandLabel('starbucks')).toBe('스타벅스')
    expect(brandLabel('paik')).toBe('빽다방')
  })

  it('shows an unknown code as is', () => {
    expect(brandLabel('compose')).toBe('compose')
  })
})

describe('tempLabel', () => {
  it('labels hot and iced, and nothing when unknown', () => {
    expect(tempLabel('hot')).toBe('핫')
    expect(tempLabel('iced')).toBe('아이스')
    expect(tempLabel(null)).toBeNull()
  })
})

describe('sizeText', () => {
  it('shows the size label with the ml', () => {
    expect(sizeText({ size_label: 'Tall', size_ml: 355 })).toBe('Tall 355ml')
  })

  it('shows only the ml without a size label', () => {
    expect(sizeText({ size_label: null, size_ml: 510 })).toBe('510ml')
  })

  it('shows - when the size is unknown', () => {
    expect(sizeText({ size_label: null, size_ml: null })).toBe('-')
  })
})
