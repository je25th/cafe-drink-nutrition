/** One drink in `drinks.json`. Field names match the file (snake_case). */
export type DrinkRecord = {
  id: string
  code: string
  brand: string
  name: string
  category: string
  temp: 'hot' | 'iced' | null
  size_label: string | null
  size_ml: number | null
  kcal: number | null
  sugar_g: number | null
  carbs_g: number | null
  protein_g: number | null
  fat_g: number | null
  sat_fat_g: number | null
  sodium_mg: number | null
  caffeine_mg: number | null
  source_url: string
  first_seen: string
  last_seen: string
}

/** The whole `drinks.json` file. */
export type DrinksFile = {
  /** Build date, `YYYY-MM-DD`; shown as the data date. */
  version: string
  /** Brand code -> that brand's latest fetch date, `YYYY-MM-DD`. */
  fetched: Record<string, string>
  drinks: DrinkRecord[]
}

const BRAND_LABELS: Record<string, string> = {
  starbucks: '스타벅스',
  paik: '빽다방',
}

const TEMP_LABELS = {
  hot: '핫',
  iced: '아이스',
} as const

/**
 * On sale when the drink was in its brand's latest fetch.
 * A brand with no fetch date counts as on sale: no "판매 종료" without evidence.
 */
export function isOnSale(drink: DrinkRecord, fetched: Record<string, string>): boolean {
  const latest = fetched[drink.brand]
  return latest === undefined || drink.last_seen === latest
}

/**
 * The parsed `drinks.json`, after a light check of its top level.
 * Per-drink fields are trusted: the scraper build validates them.
 */
export function readDrinksFile(data: unknown): DrinksFile {
  if (typeof data !== 'object' || data === null) {
    throw new Error('drinks.json is not an object')
  }
  const file = data as Record<string, unknown>
  if (typeof file.version !== 'string') {
    throw new Error('drinks.json has no version')
  }
  if (typeof file.fetched !== 'object' || file.fetched === null) {
    throw new Error('drinks.json has no fetched dates')
  }
  if (!Array.isArray(file.drinks)) {
    throw new Error('drinks.json has no drinks list')
  }
  return data as DrinksFile
}

/** The Korean brand name; an unknown code is shown as is. */
export function brandLabel(brand: string): string {
  return BRAND_LABELS[brand] ?? brand
}

/** 핫 / 아이스, or null when the temp is unknown. */
export function tempLabel(temp: DrinkRecord['temp']): string | null {
  return temp === null ? null : TEMP_LABELS[temp]
}

/** `Tall 355ml`, `510ml`, or `-` when the size is unknown. */
export function sizeText(drink: Pick<DrinkRecord, 'size_label' | 'size_ml'>): string {
  if (drink.size_ml === null) return '-'
  const ml = `${drink.size_ml}ml`
  return drink.size_label ? `${drink.size_label} ${ml}` : ml
}
