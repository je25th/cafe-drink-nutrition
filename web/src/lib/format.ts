/** A nutrition value for display: `-` when unknown (null). */
export function showValue(value: number | null): string {
  return value === null ? '-' : String(value)
}
