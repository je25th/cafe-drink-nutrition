# Cafe Drink Nutrition - Project Overview

<!-- blueprint:source-hash c7a4017e814958cc4a4ee07563b5bf43c68d6da293645c2b4b76c0940d9021a5 -->

> A mobile-first static site (Korean UI) that puts franchise cafe drink nutrition side by side, so people who watch sugar and calories can sort, filter and compare drinks across brands, per cup, including past seasonal drinks.

## Problem

Each cafe brand publishes nutrition info on its own site, in its own format, and some hide it. Seasonal drinks vanish from the brand site when the season ends. Nobody shows drinks from different brands side by side. This project collects the data into one growing file and one page.

## Users

- **Primary:** people who care about sugar and calories when ordering at a cafe, often checking on a phone while in line (including the author).
- **Maybe later:** readers of the author's cafe drink review blog.
- One access tier: anonymous, read-only. No accounts, no user data.

## Features

v1 brands: **Starbucks and Paik's (빽다방)**. Compose Coffee is after v1: its server answers our User-Agent with 403 "Access denied (Other Bot)" (261203). Build order (build-plan numbering; no Step 7). Steps 1-6b are done.

1. **Project setup** - `scraper/` (Python, pytest) and `web/` (Vite React TS) with a placeholder page.
2. **Common format** - `Drink` dataclass (one parsed drink, with `code`, no `id`/dates), `to_number(value)` (`"80"` -> 80, `".3"` -> 0.3, `""`/`"-"` -> None), `drink_id(drink)`.
3. **Starbucks: fetch** - check robots.txt/terms, one JSON per category into `scraper/raw/starbucks/`, 1-2 s apart, plus `fetched_at.txt`.
4. **Starbucks: parse** - `parse_starbucks(raw_json) -> list[Drink]`; `code` = `product_CD`; Tall/355ml; hot/iced from name and category.
5. **Build drinks.json** - 5a one run: overrides -> hot/iced for same-name pairs still null -> leave out `kcal: null` -> `drink_id` -> validate. 5b merge into the last `drinks.json` and diff, with the 10%/50% stop rules. 5c the `build` script: read raw, parse, 5a, 5b, write, print the report.
6a. **Paik's: fetch** - check robots.txt/terms, save the drink menu HTML pages (커피, 빽스치노, 음료) and `fetched_at.txt` into `scraper/raw/paik/`.
6b. **Paik's: parse** - `parse_paik(html) -> list[Drink]` with BeautifulSoup; size from "컵용량". Both brands in `drinks.json`.
8. **Drink list** - load `/drinks.json` once; a card per drink (name, brand, size ml, big sugar and kcal); "판매 종료" badge via `isOnSale` (Vitest); data date at the bottom. **Headline feature starts here.**
9. **Sort and filter** - `filterDrinks(drinks, {brand, category, temp, onSaleOnly})`, `sortDrinks(drinks, key)` (nulls last), with Vitest tests; chips, "판매 중만" toggle (off by default), sort selector (당류, 칼로리, 카페인).
10. **Drink detail** - tap a card: all nutrients, official page link, `sugarPercent(sugarG)` (100 g = 100%) with tests.
11. **Compare: select** - "+ 비교" on each card, fixed bottom bar ("비교 1/2 · 보기"), max 2, tap again to remove; selection as a pure tested function.
12. **Compare: view** - per column: name and size (ml) big; CSS bars for 당류, 칼로리, 카페인 (larger value = full width); table of other nutrients; unknown = "-".
13. **Polish and deploy** - Korean text, empty/loading states, small-screen check, deploy to GitHub Pages.

Later (not v1): compare up to 3, search inside compare, compare list in the URL, "similar drinks" grouping, Compose first if its menu pages can be collected (the user is trying to save them by hand), then more brands (Mega MGC Coffee), favorites in the browser, automatic data updates (method undecided; check whether brand sites block overseas servers), per-drink SEO pages and blog links, nearby-cafe map.

## Data model

One static file is the whole contract between `scraper/` and `web/`. **Locked by Step 5; Steps 8-12 depend on it.**

### DrinksFile (`web/public/drinks.json`)

- `version` (string, `YYYY-MM-DD`) - build date; shown in the UI as the data date
- `fetched` (object: brand -> `YYYY-MM-DD`) - each brand's latest fetch date, from `scraper/raw/<brand>/fetched_at.txt`
- `drinks` (DrinkRecord[]) - **accumulates**: never drops a drink that left the brand's site

### Drink (parser output, Python dataclass in `scraper/`)

Values are per cup at `size_ml`. Unknown = `null` (Python `None`), never `0`.

- `code` (string) - the brand's product code: Starbucks `product_CD`; Paik's has none, so the menu name as shown with all whitespace removed (keys `overrides.json`, can't catch renames). Not the identity
- `brand` (string) - `starbucks` or `paik`
- `name` (string) - Korean menu name; Paik's without its `HOT` / `ICED` marker
- `category` (string) - the brand's own category (Starbucks: its 10 menu tab names; Paik's: 커피, 빽스치노, 음료)
- `temp` (`"hot"` | `"iced"` | null)
- `size_label` (string | null) - Starbucks `Tall` (or an override such as `Bottle`); Paik's null
- `size_ml` (number | null) - Starbucks 355 unless overridden; Paik's from "컵용량", null when missing or unreadable
- `kcal` (number | null)
- `sugar_g`, `carbs_g`, `protein_g`, `fat_g`, `sat_fat_g` (number | null)
- `sodium_mg`, `caffeine_mg` (number | null)
- `source_url` (string) - the brand's official page (Starbucks: the drink page; Paik's: the category page)

### DrinkRecord (one entry in `drinks.json`, one TypeScript type in `web/`)

All Drink fields, plus:

- `id` (string) - `drink_id()`: `<brand>-<name with all whitespace removed>-<hot|iced>`, no temp part when temp is null (e.g. `starbucks-자몽허니블랙티-iced`). Unique. Opaque: code never parses it
- `first_seen` (string, `YYYY-MM-DD`) - fetch date when the drink first appeared
- `last_seen` (string, `YYYY-MM-DD`) - latest fetch date that still had it
- On sale = `last_seen` equals `fetched[brand]` (computed in the web app, `isOnSale`)

Not stored: descriptions, photos (copyright), any user data. No per-100ml values anywhere. Only the latest values are kept; older values live in git history.

### Overrides (`scraper/overrides.json`, hand-edited, committed)

- Brand -> product `code` -> fields that replace the parsed ones (e.g. `size_label`/`size_ml` for bottled or Trenta drinks, `temp` when unclear, `name` to tell two same-named drinks apart).
- Applied after parsing, before `drink_id` and validation. The report lists overrides that matched nothing.

### Raw files (`scraper/raw/<brand>/`)

- Unmodified responses (Starbucks: one JSON per category, e.g. `W0000171` = 콜드 브루; Paik's: one menu HTML page per category) plus `fetched_at.txt`. Parsers read only these; tests use small fixtures (raw files are gitignored).

### Derived rules

- **Merge (pure, tested):** seen again -> new values, `last_seen` = brand fetch date, `first_seen` kept; new -> `first_seen` = `last_seen` = fetch date; not seen -> kept unchanged. Building twice on the same raw files changes nothing.
- **Hot/iced:** "아이스" in the name -> iced; "핫" -> hot (both -> null). Starbucks: always-cold categories (콜드 브루, 프라푸치노, 블렌디드, 피지오, 리프레셔) or "피지오" in the name -> iced. Paik's: `HOT` / `ICED` in the name (with or without parentheses); 빽스치노 is always iced. Otherwise null until fixed in overrides. Same-name pair of one brand, both temp null after overrides: higher kcal -> hot, other -> iced (sugar breaks a tie; otherwise both stay null).
- **Starbucks:** every drink Tall/355ml unless fixed in overrides (bottled drinks `Bottle`/500, Trenta twins renamed "<name> 트렌타" at 887ml, MINI 709ml); numbers arrive as strings (e.g. `".3"`); no size or temp field.
- **Paik's:** each category page holds every drink's numbers and 컵용량 in the HTML; no total fat (`fat_g` null); "불검출" (not detected) -> `0`, because it is a measured value; drinks without a nutrition table have no kcal and are left out.
- **Validation (build stops on failure):** kcal >= 0 (drinks with `kcal: null` are left out and listed); no duplicate ids in one run (names both product codes); a brand's fetch date older than `drinks.json`'s; more than 10% of a brand's on-sale drinks gone in one run, or a value changing by more than 50% (old 0 -> non-zero stops; null <-> number is only listed). An option (`--accept`) accepts the diff after review.
- **Report:** `temp: null` drinks, hot/iced from a same-name pair, drinks left out without kcal, sugar warnings (sugar_g > carbs_g + 1 or sugar_g * 4 > kcal + 5; kept as published), unmatched overrides, changed ids (same code, new id), Paik's "size unknown" and "undetected -> 0", diff vs last file (added, no longer on sale, back on sale, changed).
- **Sugar %:** `sugar_g` as a percent of the Korean daily reference value, 100 g (25 g = 25%).

## Tech stack

- **Python 3.12+** (`scraper/.venv`) - one scraper per brand; `requests` for HTTP, BeautifulSoup for HTML; no headless browser unless a site needs JavaScript.
- **pytest** - parsers, `to_number`, `drink_id`, merge, validation, build.
- **React 19 + TypeScript + Vite 8** (`web/`, Node.js 20.19+) - static SPA; logic as pure functions in `web/src/lib/`, thin components, `useState` only, plain CSS bars, no state or chart libraries.
- **Vitest** - web logic (on sale, sort, filter, sugar %, compare selection); not installed yet (add with `/tests` before Step 8).
- **No** backend server, database, or login.
- **Scraping rules:** robots.txt and terms checked before each brand's first fetch; 1-2 s between requests; about once a week; clear User-Agent with the project name.

## Monetization

None in v1. Free; maybe ads after the service has real users.

## UI/UX

Mobile first, one simple page, Korean UI, clean and calm with easy-to-read numbers.

- `/` (only route) - top: brand, category and hot/iced filters, "판매 중만" toggle (off by default), sort selector (당류, 칼로리, 카페인). Below: drink cards (name, brand, size, big sugar and kcal, "판매 종료" badge when not on sale) with "+ 비교". Small data-date text.
- **Detail** (from tapping a card) - all nutrients, sugar %, official page link.
- **Compare bar** - fixed at the bottom, "비교 1/2 · 보기", opens the compare view at 2 drinks.
- **Compare view** - two columns, name and size (ml) big on top, CSS bars for the three main numbers, table for the rest. Different cup sizes are fine. State is in memory only (resets on refresh).

## Deployment

- **Host:** GitHub Pages, static. Build `cd web && npm run build` -> `web/dist/`. Vite `base` = repo name.
- **Data updates:** manual. Run the scraper build locally, review the report and diff, commit `web/public/drinks.json`.
- No env vars, database, workers or health checks.

> TODO: how `web/dist/` gets published (Pages action or a `gh-pages` branch) is not decided.

## Open questions

> Contradictions and gaps between the plans. Resolve them in the plans, then re-run /overview.

- **Paik's carbs:** project-plan §4 says Paik's has no carbs or total fat, but some Paik's drinks do show 탄수화물 and the parser reads it. Only total fat is always missing.
- **"null, never 0" vs "불검출 -> 0":** project-plan §4 says unknown is never 0; the build plan sets Paik's "불검출" to 0 as a measured value. Project-plan §4 doesn't mention it.
- **Committing drinks.json:** the build plan says "commit `drinks.json`", but it is gitignored until the publishing decision (Starbucks terms forbid republishing site content; decide before Step 13). Neither plan mentions this.
- **`source_url` of off-sale drinks:** the official page may be gone after the season; the link may 404.
- **Brand labels:** `brand` is a code (`starbucks`, `paik`); where do Korean labels for the chips and cards come from?
- **Category filter across brands:** Starbucks and Paik's use different category names. Filter by each brand's category, or map them to shared categories?
- **Per-100ml test:** project-plan §5 says Vitest covers "per-100ml logic", but both plans say no per-100ml values anywhere. Probably should read "sugar %".
- **Hosting:** project-plan §5 says "GitHub Pages or Cloudflare Pages"; build-plan settles on GitHub Pages.
- **Detail view form:** modal/sheet or inline expand (no router in v1).
