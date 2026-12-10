# Feature: Drink list

**From build-plan:** feature 8
**Build attempt:** 1
**Type:** Feature
**Status:** verified
**Branch:** feature/drink-list

## Goal

The web app loads `drinks.json` once and shows every drink as a card: name,
brand, size (ml), and big sugar and kcal numbers. Drinks no longer on sale get
a "판매 종료" badge, and the data date is shown at the bottom. This is the first
screen people use, on a phone.

## In scope

- A `DrinkRecord` / `DrinksFile` TypeScript type matching `drinks.json` (one
  type for the whole web app).
- Pure functions in `web/src/lib/`, with Vitest tests:
  - `isOnSale(drink, fetched)`: `last_seen` equals `fetched[drink.brand]`.
  - `readDrinksFile(data: unknown): DrinksFile`: a light top-level check of the
    parsed JSON (`version` string, `fetched` object, `drinks` array); throws
    otherwise. Per-drink fields are trusted (the scraper build validates them).
  - `brandLabel(brand)`: `starbucks` → 스타벅스, `paik` → 빽다방, any other
    code shown as is.
  - `tempLabel(temp)`: `hot` → 핫, `iced` → 아이스, null → no label.
  - `sizeText(drink)`: `Tall 355ml` when there is a `size_label`, `510ml`
    without one, `-` when `size_ml` is null.
- `App.tsx` loads `drinks.json` once at start, with three states:
  - loading: "불러오는 중…"
  - error (network error, non-OK response, bad JSON, or `readDrinksFile`
    throws): "데이터를 불러오지 못했어요. 새로고침해 주세요."
  - loaded: the list of cards in file order, then "데이터 기준: <version>" at
    the bottom. Zero drinks shows "음료가 없어요." instead of an empty list.
- `DrinkCard` component: name, brand label, temp label (when known), size text,
  and three big numbers, in this order: 칼로리 `<kcal>kcal`, 당류 `<sugar_g>g`
  and 카페인 `<caffeine_mg>mg` (caffeine and the order set by the user during
  review), using
  the existing `showValue` (null → `-`, 0 stays 0). A "판매 종료" badge when
  `isOnSale` is false.
- Plain CSS, mobile first, in `index.css` plus a component CSS file.

## Out of scope

- Sort, filter, the "판매 중만" toggle (Feature 9).
- Tapping a card, other nutrients, the official link, sugar % (Feature 10).
- "+ 비교" and the compare bar (Feature 11).
- Final loading/empty polish, small-screen pass, GitHub Pages deploy (Feature 13).
- Changing `drinks.json`, the scraper, or `.gitignore`.

## Build loop

`workflow.stepReview` is `feature`: build all steps, then one review at the
end. Checkpoint commits are disabled. `/complete` makes the single feature
commit.

## Build steps

- [x] 1. **Types and pure functions** - `web/src/lib/drinks.ts` with the types,
  `isOnSale`, `readDrinksFile`, `brandLabel`, `tempLabel`, `sizeText`, and
  `web/src/lib/drinks.test.ts`. Done when: `cd web && npm test` passes with
  tests for on sale (same date), off sale (older `last_seen`), a brand missing
  from `fetched` (see Data / contracts), `readDrinksFile` accepting a valid
  file and throwing on a missing `drinks` array / non-object input, both brand
  labels plus an unknown code, all three temps, and the three `sizeText` cases.
- [x] 2. **Load and show the list** - `App.tsx` loading/error/empty/loaded
  states, `web/src/components/DrinkCard.tsx` (+ CSS), data date at the bottom.
  Done when: `npm test`, `npm run build` and `npm run lint` pass, and with
  `npm run dev -- --host` (the user starts it) the page shows 457 cards and
  "데이터 기준: 2026-12-08" on the user's phone on the same Wi-Fi.

## Files / areas

- `web/src/lib/drinks.ts`, `web/src/lib/drinks.test.ts` (new)
- `web/src/lib/format.ts` (reuse `showValue`, no change expected)
- `web/src/components/DrinkCard.tsx`, `web/src/components/DrinkCard.css` (new)
- `web/src/App.tsx`, `web/src/index.css`

## Data / contracts

- Source: `web/public/drinks.json` (gitignored, built locally by
  `python -m scraper.build_drinks`). Fetched at
  `` `${import.meta.env.BASE_URL}drinks.json` `` (`/drinks.json` now; still right
  after Feature 13 sets Vite's `base`).
- `DrinksFile`: `version: string` (`YYYY-MM-DD`), `fetched: Record<string,
  string>`, `drinks: DrinkRecord[]`.
- `DrinkRecord`: `id`, `code`, `brand`, `name`, `category`, `source_url`,
  `first_seen`, `last_seen` (string); `temp: 'hot' | 'iced' | null`;
  `size_label: string | null`; `size_ml`, `kcal`, `sugar_g`, `carbs_g`,
  `protein_g`, `fat_g`, `sat_fat_g`, `sodium_mg`, `caffeine_mg`
  (`number | null`). Field names stay snake_case, as in the file.
- `isOnSale`: `drink.last_seen === fetched[drink.brand]`. When `fetched` has no
  date for the brand, the drink counts as on sale (no "판매 종료" badge without
  evidence). The build always writes every brand's date, so this only guards a
  hand-edited file.
- React key: `id` (unique, validated by the build).
- All text from the file is rendered as React text (no
  `dangerouslySetInnerHTML`).

## Testing

- Vitest (`cd web && npm test`) for everything in `web/src/lib/drinks.ts`.
- No component or browser tests (no harness; not needed for a thin list).
- The current `drinks.json` has 0 off-sale drinks, so the badge is proven by the
  `isOnSale` tests, not by the live page. Visual and phone checks are the
  user's, with the dev server they start.

## Notes for the AI

- Read `web/public/drinks.json` only to confirm the counts; don't change it.
- 457 cards render without virtualization; don't add a list library.
- The file is sorted by id (Paik's first); keep file order (sorting is Feature 9).
- Keep components thin: no logic beyond calling the `lib` functions.
- Don't start the dev server; ask the user to run
  `cd web && npm run dev -- --host` and open the Network URL on the phone.
- The user wants a plain walkthrough of new code at review (React basics:
  `useEffect`, `useState`, `fetch`).


<!-- blueprint:completion {"schemaVersion":2,"specBytes":5827,"specSha256":"719d0df9274405f4fda8544d4b29801a2bfb07f0481311bf8d2582aee7e0c6d5","branch":"refs/heads/feature/drink-list","head":"1ebbac446cdf6a72961ba071264847bb1786f02e","baseRef":"refs/heads/main","baseCommit":"1ebbac446cdf6a72961ba071264847bb1786f02e","sourceTree":"7cb5b6980e9be1fcbcc6bb18586c9951d240a9b7","landing":"local-merge","absentOptional":[]} -->

## Try it now

Run or do:

```
cd web && npm run dev -- --host
```

Open the `Network:` URL it prints (e.g. `http://192.168.x.x:5173/`) on a phone
on the same Wi-Fi.

Expected:

- "불러오는 중…" briefly, then the card list. The first card is **고구마라떼**,
  "빽다방 · 핫 · 510ml", 칼로리 **565.9**kcal, 당류 **86.7**g, 카페인 **0**mg.
- Further down, after Paik's, Starbucks cards such as "스타벅스 · 아이스 · Tall 355ml".
- 457 cards, and "데이터 기준: 2026-12-08" at the bottom.

This proves:

The app loads `drinks.json` and shows the card list (brand, hot/iced, size,
kcal, sugar, caffeine) and the data date on a phone.
