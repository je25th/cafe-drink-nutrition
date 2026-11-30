# Feature: One run

**From build-plan:** feature 5a
**Build attempt:** 1
**Branch:** feature/one-run
**Status:** verified

## Goal

Turn one run's parsed drinks into validated, id-keyed drinks with pure, tested
functions: apply `overrides.json`, set hot/iced for same-name pairs, leave out
drinks without kcal, make ids, and validate. Step 5b merges the result into the
last `drinks.json`, and Step 5c adds the script that reads and writes files.

## In scope

- New module `scraper/src/scraper/build.py` with pure functions:
  `parse_overrides`, `apply_overrides`, `pair_temps`, `drop_no_kcal`,
  `assign_ids`, `validate`, `sugar_warnings`, and `prepare_run` that chains
  them in plan order.
- The `overrides.json` format, defined in Data / contracts. The file itself
  (`scraper/overrides.json`) is written in Step 5c, from the first real run.
- Plan text changes made on 261201 before this spec: Step 5 split into
  5a/5b/5c, kcal ≥ 0, drinks with no kcal left out, `scraper/overrides.json`
  location, and the same-name hot/iced rule, in `build-plan.md`,
  `project-plan.md`, `project-overview.md` and `coding-standards.md`. They ride
  along in this feature's commit.

## Out of scope

- Reading raw files, reading or writing `overrides.json` or `drinks.json`,
  printing the report, and the accept option (Step 5c).
- Merge, `first_seen`/`last_seen`, diff, changed ids, and the 10%/50% stop
  rules (Step 5b).
- Filling in real override entries (Step 5c).
- Any change to `parse_starbucks`, `Drink` or `drink_id`.

## Build loop

`workflow.stepReview` is `feature`: build all steps, then one review for the whole
feature. `workflow.checkpointCommits` is `disabled`: no checkpoint commits.
`/complete` makes the single feature commit and merges locally.

## Build steps

- [x] 1. **Overrides** - `parse_overrides(text)` validates the JSON and returns
  the entries keyed by `(brand, code)`. `apply_overrides(drinks, overrides)`
  returns the drinks with matching fields replaced, plus the keys that matched
  nothing. Tests in `scraper/tests/test_build.py`.
  **Done when:** `cd scraper && .venv/bin/pytest` is green, with tests for a
  match, no match, and every format error in Data / contracts.
- [x] 2. **Same-name pairs and no-kcal drinks** - `pair_temps(drinks)` and
  `drop_no_kcal(drinks)` with the rules in Data / contracts.
  **Done when:** pytest is green, with tests for the hot/iced pair (the
  피넛 크림 쿠키 아인슈페너 values), a kcal tie broken by sugar, a full tie,
  a pair where one temp is already set, three same-name drinks, whitespace-only
  name differences, and dropping `kcal: None` while keeping `kcal: 0`.
- [x] 3. **Ids, validation and the chain** - `assign_ids`, `validate`, and
  `prepare_run` returning a `RunResult`. Then run `prepare_run` once on the real
  local raw files with empty overrides (a one-off command, nothing committed).
  **Done when:** pytest is green, and the one-off run stops with exactly the
  problem we expect from the 261201 data: 4 duplicate ids, all Trenta twins
  (콜드 브루, 아이스 자몽 허니 블랙 티, 딸기 아사이 레모네이드 스타벅스
  리프레셔, 복숭아 아이스 티). 피넛 크림 쿠키 아인슈페너 no longer collides
  because the pair rule splits it. (Before step 4 the run also stopped on 3
  sugar > carbs + 1 drinks; step 4 made that a warning.)
- [x] 4. **Sugar warnings** (added 261201 during review: the user added a
  sugar vs kcal check, then decided not to guess fixed values, so both sugar
  checks only warn and the brand's values are kept) - `validate` checks only
  kcal < 0; `sugar_warnings(drinks)` and `RunResult.sugar_warnings` list
  sugar > carbs + 1 and sugar × 4 > kcal + 5 with the reason. Plan text updated
  (5a, 5c report, Validation tolerance, project-plan Validation, overview
  Validation and Report, coding-standards).
  **Done when:** pytest is green, and on the 261201 data the warnings list
  exactly the 3 sugar > carbs + 1 drinks (말차 폭포 유자 블렌디드, 라이트 핑크
  자몽 피지오, 시트러스 가든 민트 티) and the 2 제주팔삭 & 자몽 허니 블랙 티
  drinks (38g sugar = 152 kcal, shown as 140). 서울 석양 오미자 피지오 (156 vs
  155) stays out as rounding.

## Files / areas

- New: `scraper/src/scraper/build.py`
- New: `scraper/tests/test_build.py`
- Read only: `scraper/src/scraper/drink.py` (`Drink`, `drink_id`)
- Already edited (plan text): `blueprint/build-plan.md`,
  `blueprint/project-plan.md`, `blueprint/context/project-overview.md`
  (source hash refreshed), `blueprint/context/coding-standards.md`

## Data / contracts

**`overrides.json` format** (hand-edited, committed at `scraper/overrides.json`
in Step 5c). A JSON object: brand → product code → fields to replace.

```json
{
  "starbucks": {
    "9200000004770": { "name": "콜드 브루 트렌타", "size_label": "Trenta", "size_ml": 887 }
  }
}
```

`parse_overrides(text: str) -> dict[tuple[str, str], dict[str, object]]` raises
`ValueError` starting with `overrides.json` (plus `<brand> <code>` for entry
errors) when:

- the text isn't JSON, or the top level, a brand value, or an entry isn't an object
- an entry is empty
- a field isn't an overridable `Drink` field: everything except `code` and `brand`
  (a typo like `size` must not be silently ignored)
- a value has the wrong type: `name`, `category`, `source_url` → non-empty
  string; `size_label` → string or null; `temp` → `"hot"`, `"iced"` or null;
  `size_ml` → int or null; nutrient fields → int, float or null (not bool)

`apply_overrides(drinks, overrides) -> tuple[list[Drink], list[tuple[str, str]]]`:
replace fields with `dataclasses.replace` on drinks whose `(brand, code)`
matches, keep order, and return unmatched keys sorted.

**Same-name pairs** (`pair_temps(drinks) -> tuple[list[Drink], list[Drink]]`):
group by brand + name with all whitespace removed (the same key `drink_id`
uses). Apply only when a group has exactly 2 drinks and both have
`temp is None`. The one with higher `kcal` → `"hot"`, the other → `"iced"`.
If the kcal values are equal or either is None, compare `sugar_g` the same way.
If that is still undecided, both stay None. Returns the drinks in order and
the drinks whose temp was set (for the report).

**No kcal** (`drop_no_kcal(drinks) -> tuple[list[Drink], list[Drink]]`): kept
drinks and left-out drinks (`kcal is None`). `kcal: 0` is kept (brewed teas).

**Ids** (`assign_ids(drinks) -> dict[str, Drink]`): `drink_id` for each, in
order. Duplicates raise one `ValueError` listing every duplicate id with all its
product codes, for example
`duplicate ids (tell them apart in overrides.json): starbucks-콜드브루-iced: 9200000004770, 9200000000038`.

**Validation** (`validate(drinks: dict[str, Drink]) -> None`): raises one
`ValueError` listing every drink with `kcal < 0`, one line each with brand,
code and name.

**Sugar warnings** (`sugar_warnings(drinks: dict[str, Drink]) -> list[tuple[Drink, str]]`):
each drink and reason, in drink order, never a stop. Values stay as the brand
published them (no guessed fixes, the user's decision on 261201):

- `sugar_g > carbs_g + 1` (both known): sugar is part of carbs; 1g covers rounding.
  Reason text `sugar_g 16 > carbs_g 0 + 1`.
- `sugar_g * 4 > kcal + 5` (both known): sugar has 4 kcal/g; 5 kcal covers kcal
  shown in steps of 5 and sugar rounded to 1g. Reason text
  `sugar_g 38 x 4 > kcal 140 + 5`.

A drink can appear twice when both apply.

**Chain** (`prepare_run(drinks, overrides) -> RunResult`), in this order:
apply overrides → pair temps → drop no kcal → assign ids → validate.
`RunResult` is a frozen dataclass with `drinks: dict[str, Drink]`,
`unmatched_overrides`, `paired`, `dropped`, `sugar_warnings` (computed after
validation). Step 5c prints the report from it.

Errors are `ValueError`, as in `parse_starbucks`. No new dependencies.

## Testing

pytest (`cd scraper && .venv/bin/pytest`) is the gate. 76 tests pass on main
(run on 261201 after Step 4 landed).

- `parse_overrides`: a valid file, and one test per error in the list above,
  checking the message prefix.
- `apply_overrides`: replaced fields, untouched non-matching drinks, unmatched
  keys sorted, a key for another brand.
- `pair_temps` and `drop_no_kcal`: the cases in build step 2.
- `assign_ids`: unique ids, and two duplicate groups listed in one error.
- `validate`: kcal 0 and a sugar problem pass, several kcal < 0 drinks in one
  error.
- `prepare_run`: an override that fixes a duplicate (rename), an override that
  sets kcal on a no-kcal drink (kept), and the pair rule running after overrides.
- `sugar_warnings`: the 제주팔삭 case, the 오미자 rounding case, the exact
  edge (40 = 35 + 5, no warning), unknown sugar, kcal 0 with sugar 0, the
  피지오 carbs case, 1g rounding (6 vs 5), unknown carbs, and one drink with
  both warnings. `prepare_run` keeps the warned drink's values unchanged.
- The real-data runs in steps 3 and 4 are manual checks, not tests.

## Notes for the AI

- Build test drinks with a small `make_drink(**changes)` helper, like
  `tests/test_drink.py` does.
- Keep `build.py` free of file and network I/O; Step 5c adds the script part.
- Real data facts (261201, 215 Starbucks drinks with the new temp rule): 14
  brewed teas have kcal 0; 2 drinks (에스프레소 플라이트, 에스프레소 플라이트
  도산) have no numbers at all; 5 duplicate ids before the pair rule; 3 drinks
  have sugar > carbs + 1.
- The 3 sugar > carbs + 1 drinks look like brand data errors (for example
  라이트 핑크 자몽 피지오: sugar 16, carbs 0). They are kept as published and
  only warned about. Overrides can still set a value checked on the drink page.
- Open question still in the overview, handled by Step 5b's report: an override
  that sets a temp changes the id. 5b reports "same code, new id", and old
  records are cleaned up by hand.


<!-- blueprint:completion {"schemaVersion":2,"specBytes":9943,"specSha256":"92071770ade984fa22a6ab116a76452f924699251848b534b5dee4f9e72c77f6","branch":"refs/heads/feature/one-run","head":"bfdd2f90b1b43c0db4901f703207b8c3d4f17004","baseRef":"refs/heads/main","baseCommit":"bfdd2f90b1b43c0db4901f703207b8c3d4f17004","sourceTree":"95604a55160db49feea81827223c855ce5717b60","landing":"local-merge","absentOptional":[]} -->

## Try it now

Run or do:

```
cd scraper && .venv/bin/python -c "from scraper.build import prepare_run, parse_overrides; from scraper import Drink; d = lambda code, kcal: Drink(code=code, brand='starbucks', name='피넛 크림 쿠키 아인슈페너', category='에스프레소', temp=None, size_label='Tall', size_ml=355, kcal=kcal, sugar_g=None, carbs_g=None, protein_g=None, fat_g=None, sat_fat_g=None, sodium_mg=None, caffeine_mg=None, source_url='u'); r = prepare_run([d('9200000007430', 470), d('9200000006976', 345)], parse_overrides('{}')); print(list(r.drinks))"
```

Expected:

```
['starbucks-피넛크림쿠키아인슈페너-hot', 'starbucks-피넛크림쿠키아인슈페너-iced']
```

This proves:

Two same-name drinks with no temp are split into hot and iced by kcal and get
different ids.
