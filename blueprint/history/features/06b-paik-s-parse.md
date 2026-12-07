# Feature: Paik's: parse

**From build-plan:** feature 6b
**Build attempt:** 1
**Branch:** feature/paik-s-parse
**Status:** verified

## Goal

Turn the saved Paik's (빽다방) menu pages in `scraper/raw/paik/` into `Drink`
records with a BeautifulSoup parser, and wire Paik's into the build. After the
first real build, both brands are in `web/public/drinks.json` and Paik's drinks
show up in the build report.

## In scope

- `beautifulsoup4` as a scraper dependency (the settled HTML library), parsed
  with the standard-library `html.parser`.
- `scraper/src/scraper/parse_paik.py`: `parse_paik(html, slug)` for one category
  page (`menu_coffee`, `menu_ccino`, `menu_drink`), plus the Paik's hot/iced rule
  and name cleanup.
- Values the site shows as "불검출" (not detected) become `0`, and the build
  report lists each one (user decision, 261208).
- `HOT` / `ICED` markers are removed from `name` (user decision, 261208);
  `code` keeps the name as shown, with whitespace removed (decision 261203).
- The 빽스치노 category is always iced, like Starbucks' 프라푸치노 (user
  decision, 261208).
- `build_drinks.py` reads both brands. Two new report sections: drinks with an
  unknown size, and values set from "불검출" to 0.
- The first real build with both brands.
- Record the three decisions in `blueprint/build-plan.md` Settled decisions.

## Out of scope

- Moving Starbucks onto `fetch_common.py` or any shared parse code. That is one
  later `/fix` (decision 261203). This feature only collects candidates (see
  Notes for the AI).
- Compose, the web app, and any change to the merge or diff rules.
- Fetching new raw files. The build uses the existing `scraper/raw/paik/`
  (fetched 2026-12-03) and `scraper/raw/starbucks/` files.
- Paik's overrides. Only add one if the first real build shows a need, after
  telling the user.

## Build loop

`workflow.stepReview` is `feature`: build the steps in order without stopping
for review after each one, run the tests after each step, and stop for review
once at the end. `workflow.checkpointCommits` is `disabled`: no checkpoint
commits. `/complete` makes the one feature commit.

## Build steps

- [x] **1. Parse one Paik's page.** Add `beautifulsoup4` to `dependencies` in
  `scraper/pyproject.toml` and install it into `scraper/.venv` with
  `.venv/bin/pip install -e '.[dev]'` (a network install: ask the user first).
  Add `parse_paik(html: bytes | str, slug: str) -> PaikPage` in
  `scraper/src/scraper/parse_paik.py`, where `PaikPage` holds `drinks:
  list[Drink]` and `undetected: list[tuple[str, str]]` (code, field name), using
  the page rules in Data / contracts. In this step `name` is the menu name as
  shown and `temp` is `None`; step 2 adds both rules. Add small hand-made HTML
  fixtures in `scraper/tests/fixtures/paik/` with the real page structure and
  names and numbers only (no descriptions, images or allergy text; raw files
  stay gitignored). Done when: `.venv/bin/pytest` passes with tests for every
  page rule and every error case below.
- [x] **2. Hot/iced and name cleanup.** Add `paik_temp(name, slug)` and the name
  cleanup from Data / contracts, and use them in `parse_paik`. Done when:
  pytest passes with tests for `(HOT)`, `(ICED)`, a trailing ` HOT` / ` ICED`
  with no parentheses, "아이스" (e.g. 복숭아 아이스티), both signals → `None`,
  빽스치노 → iced, a 음료 drink with no signal → `None`, and `HOT` inside a
  longer Latin word not counting.
- [x] **3. Wire Paik's into the build.** In `build_drinks.py`, add
  `read_paik(raw_dir)` (every page in `fetch_paik.CATEGORIES`, plus
  `fetched_at.txt`), make `run` read both brands with `fetched = {"starbucks":
  ..., "paik": ...}`, and add the two report sections (format below). Update
  `scraper/tests/test_build_drinks.py` so its raw folder has a small Paik's page
  set too. Done when: pytest passes, with tests that `read_paik` returns the
  fixture drinks and the fetch date, that a missing Paik's file fails the
  build without writing, and that both new report sections print entries and
  "none".
- [x] **4. First real build and docs.** Run `.venv/bin/python -m
  scraper.build_drinks` on the existing raw files and read the report with the
  user. Expected: about 244 Paik's drinks added (246 on the pages; the 2
  콜드브루 커피원액 concentrates have no nutrition table and are left out
  without kcal), Starbucks unchanged, the "불검출 → 0" section lists 8 sugar
  and 4 caffeine values, and "temp unknown" lists the Paik's drinks with no
  hot/iced signal (about 28, e.g. juices and smoothies). If the diff stops the
  build, show the user the reason and ask before `--accept`. Then run the
  build a second time. Update `blueprint/build-plan.md` Settled decisions: add
  the Paik's hot/iced signals (`HOT` / `ICED`, 빽스치노 always iced) to the
  Hot/iced line, and add one Paik's line (code = name without whitespace;
  `HOT` / `ICED` removed from the name; "불검출" → 0, listed in the report;
  size from 컵용량, `size_label` null). Done when: `drinks.json` has
  `fetched` for both `paik` (2026-12-03) and `starbucks`, contains both brands'
  drinks, the second build reports no changes and leaves the file
  byte-identical, and pytest passes.

## Files / areas

- `scraper/pyproject.toml` - add `beautifulsoup4` to `dependencies`.
- `scraper/src/scraper/parse_paik.py` (new) - `PaikPage`, `parse_paik`,
  `paik_temp`, name cleanup.
- `scraper/src/scraper/build_drinks.py` - `read_paik`, `run` reads both brands,
  `format_report` gets the two new sections.
- `scraper/src/scraper/fetch_paik.py` - read only: reuse `CATEGORIES` (slug →
  category name) and `MENU_URL`.
- `scraper/tests/test_parse_paik.py` (new), `scraper/tests/fixtures/paik/`
  (new, hand-made), `scraper/tests/test_build_drinks.py` (updated).
- `blueprint/build-plan.md` - Settled decisions only (step 4).
- `web/public/drinks.json` - rebuilt locally; stays gitignored (decision
  261202).

## Data / contracts

**Page rules (`parse_paik`).** `slug` must be a key of `fetch_paik.CATEGORIES`,
otherwise `ValueError`. Parse with `BeautifulSoup(html, "html.parser")`.

- The page must have exactly one `div.menu_list`. Drinks are the
  `p.menu_tit` elements inside it, in page order; each drink's data is inside
  the nearest `li` holding that `p.menu_tit`. The recommended slider above the
  list (`best_tit`) is ignored. No `menu_list`, or 0 drinks in it →
  `ValueError` (the layout may have changed).
- Name: the `p.menu_tit` text, stripped. Empty → `ValueError`.
- `code`: the name as shown with all whitespace removed (before the step 2
  cleanup). `brand`: `"paik"`. `category`: `CATEGORIES[slug]` (커피, 빽스치노,
  음료). `source_url`: `MENU_URL.format(slug=slug)` (the category page; Paik's
  has no page per drink).
- Size: the `p.menu_ingredient_basis` whose text contains "컵용량". Its text
  must match `컵용량 : <digits> ml` (spaces optional; a missing final `l` is
  accepted, because the site has one "510m"). The digits are `size_ml`. No
  컵용량 line, or text that doesn't match → `size_ml = None` (shown in the
  report). `size_label` is always `None`.
- Nutrition: each `ul.ingredient_table > li` has two `div`s, label and value.
  To read a label, remove all whitespace, then split off an optional trailing
  `(unit)`. Known labels:

  | Label | Field | Unit |
  |---|---|---|
  | 칼로리, 열량 | `kcal` | kcal |
  | 당류 | `sugar_g` | g |
  | 탄수화물 | `carbs_g` | g |
  | 단백질 | `protein_g` | g |
  | 포화지방 | `sat_fat_g` | g |
  | 나트륨 | `sodium_mg` | mg |
  | 카페인 | `caffeine_mg` | mg |
  | 에리스리톨 | ignored | g |

  A label that isn't in the table, a unit that differs from the table, or the
  same field twice in one drink → `ValueError`. A label with no unit is
  accepted. Fields with no row are `None`; `fat_g` is always `None` (Paik's
  shows no total fat). An empty table gives all `None`; the build then leaves
  the drink out (no kcal) and the report lists it.
- Values: the stripped text "불검출" → `0`, and `(code, field)` goes into
  `undetected`. Anything else goes through `to_number` ("" and "-" → `None`);
  any other non-number → `ValueError`.
- Errors name the brand, page and drink, like Starbucks: `paik menu_coffee
  drink 3 (<code>): ...`.

**Hot/iced and name (step 2).**

- Hot signal: `HOT` as an uppercase Latin word on its own (not part of a
  longer Latin word), or "핫". Iced signal: `ICED` the same way, or "아이스".
  One kind of signal → that temp. Both kinds → `None`. Neither → `"iced"` for
  `menu_ccino` (빽스치노), else `None`.
- `name`: remove `(HOT)` / `(ICED)` (spaces inside the parentheses allowed) and
  standalone `HOT` / `ICED` words, collapse whitespace runs to one space, and
  strip. Empty after cleanup → `ValueError`. Other parentheses stay
  (`(BASIC)`, `(SOFT)`, `(아샷추)`). Example: "시그니처 딥크림라떼 (HOT)" →
  name "시그니처 딥크림라떼", temp hot, code "시그니처딥크림라떼(HOT)", id
  `paik-시그니처딥크림라떼-hot`.

**Report (step 3).** Two new sections in `format_report`, in the existing
`_section` style, placed after "temp unknown":

- `size unknown: N`, one line per drink in this run with `size_ml` null:
  `<id> (<code>)`.
- `undetected -> 0: N`, one line per undetected value: `paik <code>: <field>`.

**drinks.json.** No format change. A new brand key `paik` appears in `fetched`,
and Paik's records use the existing `DrinkRecord` fields.

## Testing

- `scraper/tests/test_parse_paik.py` with fixtures in
  `scraper/tests/fixtures/paik/`: a page with a few drinks covering both label
  spellings (`칼로리(kcal)`, `칼로리 (kcal)`, plain `칼로리`, `열량`), trailing
  spaces in values, 탄수화물 present and absent, 에리스리톨, "불검출", "-" and
  "", a missing caffeine row, an empty table, 660ml / "510m" / no 컵용량, and a
  slider item that must be ignored. Error cases: unknown slug, no `menu_list`,
  0 drinks, empty name, unknown label, wrong unit, duplicate field, a
  non-number value.
- `paik_temp` and name cleanup cases from step 2.
- `test_build_drinks.py`: `read_paik`, the missing-file failure, and the two
  report sections.
- Test command: `cd scraper && .venv/bin/pytest` (204 passed before this
  feature). The first real build in step 4 is the end-to-end check; it is run
  by hand, not in pytest, because raw files are gitignored.

## Notes for the AI

- [위험 높음] warning in Korean at the top of `parse_paik.py`, like
  `fetch_paik.py`: the parser depends on the Paik's theme's class names
  (`menu_list`, `menu_tit`, `menu_ingredient_basis`, `ingredient_table`). When
  the theme changes, it stops with a `ValueError` instead of writing wrong data,
  and the selectors must be fixed by hand.
- The label spellings come from the 2026-12-03 raw files: 칼로리 and 열량,
  with or without a space before the unit, sometimes with no unit, and stray
  spaces. Values have trailing spaces, "-", "" and "불검출".
- Don't import parse code from `parse_starbucks.py`. The "아이스"/"핫" part of
  the hot/iced rule is duplicated on purpose for now.
- **Shared-code candidates for the later Starbucks `/fix`.** Add each one here
  as it is found while building:
  - The "아이스"/"핫" hot/iced signals (`starbucks_temp` and `paik_temp`).
  - The number-reading step (`to_number` plus the field name in the error).
  - The error-location prefix (`<brand> <page> item/drink <n> (<code>)`), built
    by hand in both parsers.
  - `read_starbucks` and `read_paik` both read `fetched_at.txt` and loop over
    the brand's `CATEGORIES`; one `read_brand` helper could do both.
- The user wants a plain walkthrough of new code at review, with Python basics
  explained simply (BeautifulSoup, `select`, regex groups).
- Ask before the `pip install` (network) and before `--accept`.


<!-- blueprint:completion {"schemaVersion":2,"specBytes":11957,"specSha256":"19eaa4b263ea1ee64defd8ff677ed68da54f4a4ba08f2449a12c14a446d87b94","branch":"refs/heads/feature/paik-s-parse","head":"8e3ed3050abd87e006cbf330deb46ade313b9f1e","baseRef":"refs/heads/main","baseCommit":"8e3ed3050abd87e006cbf330deb46ade313b9f1e","sourceTree":"e0519fd5567b7146aae883e7c3c4d6c2b5ba7124","landing":"local-merge","absentOptional":[]} -->

## Try it now

Run or do:

```
cd scraper && .venv/bin/python -m scraper.build_drinks
```

Expected:

```
undetected -> 0: 12
...
added: 0
...
stop reasons: 0
  none
Wrote .../web/public/drinks.json (457 drinks)
```

This proves:

The build reads the Paik's pages together with Starbucks, lists the values read
from "불검출" as 0 in the report, and a rebuild on the same raw files adds
nothing.
