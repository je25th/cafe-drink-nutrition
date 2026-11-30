# Feature: Starbucks: parse

**From build-plan:** feature 4
**Build attempt:** 1
**Branch:** feature/starbucks-parse
**Status:** verified

## Goal

Turn one saved Starbucks category file (`scraper/raw/starbucks/<code>.json`) into
a list of `Drink` objects with a pure function, tested against a committed,
trimmed fixture. Find out why some Starbucks drinks share a name.

## In scope

- `parse_starbucks(raw, category_code) -> list[Drink]` in a new module
  `scraper/src/scraper/parse_starbucks.py`.
- A pure hot/iced function for Starbucks names and categories (rule below,
  widened by the user on 261201).
- Update the hot/iced rule sentence in `blueprint/build-plan.md` (Technical
  decisions, "Hot/iced from the name") and the matching line in
  `blueprint/context/project-overview.md` (Data rules, "Hot/iced") to the new rule.
- A trimmed cold brew fixture `scraper/tests/fixtures/starbucks/W0000171.json`
  plus inline test items for edge cases.
- A one-off run over all 10 local raw files, and a manual look at the
  same-name pairs and the `source_url` pattern. Findings are recorded in this
  spec's Notes.

## Out of scope

- Overrides, `drink_id` calls, validation, merging, the report and writing
  `drinks.json` (Step 5).
- Fixing sizes of bottled drinks or bigger-size twins (Step 5 overrides).
- The 25 decaf / 1/2 decaf / blonde variants that exist only in the all-drinks
  list: `fetch_starbucks` doesn't download that list, so the parser never sees them.
- Any change to `fetch_starbucks.py` behavior, and new dependencies.

## Build loop

`workflow.stepReview` is `feature`: build all steps, then one review for the whole
feature. `workflow.checkpointCommits` is `disabled`: no checkpoint commits.
`/complete` makes the single feature commit and merges locally.

## Build steps

- [x] 1. **Hot/iced rule** - add `starbucks_temp(name, category_code)` in
  `parse_starbucks.py` with the rule in Data / contracts, and update the rule
  sentence in `build-plan.md` and `project-overview.md` to match. Tests in
  `scraper/tests/test_parse_starbucks.py` cover each branch.
  **Done when:** `cd scraper && .venv/bin/pytest` is green, and both plan
  files state the same new rule.
- [x] 2. **Parser and fixture** - write the trimmed fixture (Notes for the AI
  has the command), then `parse_starbucks`. Tests: the fixture gives 22 drinks
  with the right `code`, numbers, `".3"` → 0.3, Tall/355, brand, category
  `콜드 브루`, temp `iced`, and source URL; both "콜드 브루" items are kept with
  codes `9200000004770` and `9200000000038`; inline items cover empty values →
  None, edge whitespace in names, and every error case in Data / contracts.
  **Done when:** pytest is green and the fixture holds only the parser's
  fields (no `content`, no image paths).
- [x] 3. **Real-data check and same-name investigation** - run the parser over
  all 10 local raw files with a one-off command (nothing committed). Then, for
  each same-name pair below, open both drink pages
  (`https://www.starbucks.co.kr/menu/drink_view.do?product_cd=<code>`) in a
  browser, or with slow requests 1-2 s apart that save nothing in the repo.
  Record why each pair shares a name, and whether the `source_url` pattern
  opens the right drink, under "Findings" in Notes for the AI.
  **Done when:** the run parses 215 drinks without error with temps
  iced 122 / hot 3 / null 90 (counted from the raw data on 261201 with the new
  rule), and the findings are written down.

## Files / areas

- New: `scraper/src/scraper/parse_starbucks.py`
- New: `scraper/tests/test_parse_starbucks.py`
- New: `scraper/tests/fixtures/starbucks/W0000171.json` (committed, trimmed)
- Read only: `scraper/src/scraper/drink.py` (`Drink`, `to_number`),
  `scraper/src/scraper/fetch_starbucks.py` (`CATEGORIES`, imported for names)
- Text edit: `blueprint/build-plan.md` (hot/iced line only),
  `blueprint/context/project-overview.md` (hot/iced line only; `/complete`
  refreshes its source hash)

## Data / contracts

**Input.** `raw` is the bytes or text of one saved category file: a JSON object
whose `"list"` is an array of drink objects. `category_code` is the file's code
(for example `W0000171`); it must be a key of `fetch_starbucks.CATEGORIES`.
The raw data has no usable top-level category (`f_CATE_CD` is `//W0000001` for
some categories), so the caller passes the code. Step 5 gets it from the file name.

**Fields read per item** (all strings in the raw data):

| Raw field | Drink field |
|---|---|
| `product_CD` | `code` |
| `product_NM` | `name`, edge whitespace stripped (raw has `'브루드 커피 '`) |
| `kcal` | `kcal` |
| `sugars` | `sugar_g` |
| `chabo` | `carbs_g` |
| `protein` | `protein_g` |
| `fat` | `fat_g` |
| `sat_FAT` | `sat_fat_g` |
| `sodium` | `sodium_mg` |
| `caffeine` | `caffeine_mg` |

Numbers go through `to_number`, so `""` → None (the two "에스프레소 플라이트"
drinks have every number empty and are kept with None). Fixed values:
`brand="starbucks"`, `category=CATEGORIES[category_code]` (the 10 menu tab
names, the user's choice on 261201), `size_label="Tall"`, `size_ml=355`,
`source_url="https://www.starbucks.co.kr/menu/drink_view.do?product_cd=<code>"`.
Output keeps the raw order. Same-name items are all kept; Step 5 stops on
duplicate ids.

**Hot/iced rule** (`starbucks_temp(name, category_code)`, first match wins):

1. Name contains both "아이스" and "핫" → `None` (unclear).
2. Name contains "아이스" anywhere → `"iced"` (also "복숭아 아이스 티",
   "플러피 판다 아이스 초콜릿").
3. Name contains "핫" → `"hot"`.
4. Always-cold category → `"iced"`: `W0000171` 콜드 브루, `W0000004`
   프라푸치노, `W0000005` 블렌디드, `W0000061` 스타벅스 피지오, `W0000422`
   스타벅스 리프레셔.
5. Name contains "피지오" → `"iced"` ("제주 오션 파인애플 피지오" sits in 기타 제조 음료).
6. Otherwise `None`, fixed later in `overrides.json`.

New plan sentence (same meaning in both files): name contains "아이스" → iced;
name contains "핫" → hot (both → null); always-cold Starbucks categories
(콜드 브루, 프라푸치노, 블렌디드, 피지오, 리프레셔) or "피지오" in the name →
iced; otherwise null until fixed in `overrides.json`.

**Errors.** Each raises `ValueError` with a message that starts
`starbucks <category_code>` and, for item errors, names the `product_CD`
(or the item's position when the code is missing):

- unknown `category_code`
- `raw` isn't JSON, or has no `"list"` array
- an item that isn't an object, or is missing any field read above
- empty `product_CD` or an empty name after stripping
- a number `to_number` rejects (its ValueError is re-raised with the context)

An empty `"list"` returns `[]`. Fetch already refuses empty categories.

## Testing

pytest (`cd scraper && .venv/bin/pytest`) is the gate; 45 tests pass on main
(run on 261201).

- `starbucks_temp`: each rule branch, including mid-name "아이스", "핫",
  the both-words case, each always-cold code, "피지오" outside its category,
  and the null fallback (for example "카페 아메리카노" in `W0000003`).
- `parse_starbucks` with the fixture: count 22, the two "콜드 브루" codes, one
  full `Drink` compared field by field (나이트로 바닐라 크림: 80 kcal, sugar 10,
  carbs 10, protein 1, fat 2.7, sat fat 2, sodium 40, caffeine 232), and
  `".3"` → 0.3 (오트 콜드 브루 `sat_FAT`).
- Inline items: empty values → None, stripped name, bytes and str input, and one
  test per error case with its message checked.
- Step 3's full run is a manual check, not a test (raw files aren't committed).

## Notes for the AI

- Fixture: trim the local raw file once, keeping `{"list": [...]}` and only the 10
  fields in the table, in raw order, with `ensure_ascii=False` and a 2-space indent.
  Raw files are gitignored because they hold descriptions; the fixture must not.
- Import `CATEGORIES` from `scraper.fetch_starbucks`. Don't copy the names.
- Keep the module free of I/O; reading files belongs to Step 5's build.
- Raw data facts (261201): 215 drinks, all `product_CD` unique, `hot_YN` and
  `standard`/`unit` always empty (no size or temp field), `sold_OUT` always `N`.
- Same-name pairs to investigate in Step 3 (code, kcal, caffeine, first date):
  - 콜드 브루: `9200000004770` (5, 360, 20230720) / `9200000000038` (5, 155, 20160418)
  - 아이스 자몽 허니 블랙 티: `9200000004769` (345, 75, 20230720) / `9200000000190` (125, 30, 20160906)
  - 딸기 아사이 레모네이드 스타벅스 리프레셔: `9200000004753` (265, 73, 20230720) / `9200000003763` (105, 30, 20220823)
  - 복숭아 아이스 티: `9200000005310` (255, 70) / `9200000005307` (110, 30), both 20240610
  - 피넛 크림 쿠키 아인슈페너: `9200000007430` (470, 75, 20261125) / `9200000006976` (345, 75, 20260623)

  Guess to confirm, not a fact: the larger twins registered on 20230720 may be a
  bigger cup size sold as its own product. If so, Tall/355 is wrong for them and
  Step 5 overrides fix `size_label`/`size_ml` and `name`.
- Bottled juices (`W0000062`, names like "망고주스 190ML") also get Tall/355 here
  by the plan. Step 5 overrides fix them.

### Findings

Checked on 261201 (one-off run over the 10 local raw files, and 10 drink pages
fetched 1.5 s apart into `<scratchpad>`, nothing saved in the repo).

- Full run: 215 drinks parsed, no error; temps iced 122 / hot 3 / null 90.
  The 3 hot: 복숭아 핫 티, 시그니처 핫 초콜릿, 플러피 판다 핫 초콜릿.
- `source_url` pattern works: each page's JSON-LD names the drink with that
  `product_cd`.
- **Why names repeat: Trenta (887ml).** Starbucks sells the Trenta size as a
  separate product with the same name. The drink page's JSON-LD says
  `사이즈: Trenta(트렌타)`, `용량: 887ml` for the larger twin and `Tall` / `355ml`
  for the other:
  - 콜드 브루: `9200000004770` Trenta, `9200000000038` Tall
  - 아이스 자몽 허니 블랙 티: `9200000004769` Trenta, `9200000000190` Tall
  - 딸기 아사이 레모네이드 스타벅스 리프레셔: `9200000004753` Trenta, `9200000003763` Tall
  - 복숭아 아이스 티: `9200000005310` Trenta, `9200000005307` Tall
- **Not confirmed: 피넛 크림 쿠키 아인슈페너.** `9200000006976` (20260623) is
  Tall/355ml, 345 kcal. `9200000007430` (20261125) has the same description,
  470 kcal, and no size on its page. It may be a new recipe or another size.
  Check it on the site or app before Step 5's override.
- **Sizes vary beyond Trenta (affects Step 5).** The list response's `standard`
  and `unit` are always empty, but the drink page fills its size line from the
  same fields in its detail data: 12 oz → Tall 355ml, and also Short, Grande,
  Venti, and ml units. The page also hard-codes `MINI / 709ml` for
  `9200000003655`-`57`, `Bottle / 500ml` for `9200000003661` (시그니처 더 블랙
  콜드 브루), and Trenta from an admin list (`/common/getAdmData.do`,
  `TRENTA_SKU_LIST`). So the plan's "every Starbucks drink is Tall/355ml" may be
  wrong for more drinks than these pairs. Decide before Step 5 whether to read
  sizes from drink pages or fix them in `overrides.json`.


<!-- blueprint:completion {"schemaVersion":2,"specBytes":11218,"specSha256":"cc87ed9c65b04be11a9773d5c6d42eab067f372b876476e30e12bdaa3a2131e2","branch":"refs/heads/feature/starbucks-parse","head":"cb3c4c875f1b039f501bd958749a71240443b79e","baseRef":"refs/heads/main","baseCommit":"cb3c4c875f1b039f501bd958749a71240443b79e","sourceTree":"f75b953d20f77a1f537d8081be3146a5f0f2b611","landing":"local-merge","absentOptional":[]} -->

## Try it now

Run or do:

```
cd scraper && .venv/bin/python -c "from pathlib import Path; from scraper.parse_starbucks import parse_starbucks; ds = parse_starbucks(Path('tests/fixtures/starbucks/W0000171.json').read_bytes(), 'W0000171'); print(len(ds)); print([d.code for d in ds if d.name == '콜드 브루']); print(ds[0].name, ds[0].temp, ds[0].size_ml, ds[0].kcal, ds[0].fat_g)"
```

Expected:

```
22
['9200000004770', '9200000000038']
나이트로 바닐라 크림 iced 355 80 2.7
```

This proves:

The parser reads the committed cold brew fixture into 22 drinks, keeps both
same-name "콜드 브루" items by code, converts number strings, and marks the
cold brew category iced.
