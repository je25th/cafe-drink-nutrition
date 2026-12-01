# Feature: Merge and diff

**From build-plan:** feature 5b
**Build attempt:** 1
**Branch:** feature/merge-and-diff
**Status:** verified

## Goal

Pure, tested functions that merge one run's validated drinks (the output of
5a's `prepare_run`) into the records of the last `drinks.json`, describe what
changed (the diff), and name the reasons the build must stop (more than 10% of
a brand's on-sale drinks left, or a value changed by more than 50%). Step 5c
calls them from the build script, prints the diff, and offers the "accept"
option. Merging the same input twice changes nothing.

## In scope

- `DrinkRecord`: every `Drink` field plus `id`, `first_seen`, `last_seen`.
- Reading the last `drinks.json` text into `version`, `fetched` and records,
  with a clear error for a malformed or hand-broken file.
- Merge: seen again, new, and not seen (see Data / contracts).
- Diff: added, no longer on sale, back on sale, changed values, changed ids
  (same brand + code, new id).
- Stop reasons: the 10% rule per brand and the 50% rule per value. The function
  returns them; it does not decide about "accept".

## Out of scope

- File I/O, reading `fetched_at.txt`, writing `drinks.json`, JSON field order,
  `version` (build date), printing the report, the accept option (all 5c).
- `scraper/overrides.json` contents (5c).
- Cleaning up old records after an id change. The diff lists them; the owner
  deletes them by hand (see Open questions).
- Web types and `isOnSale` (Step 8).

## Build loop

`workflow.stepReview` is `feature`: build all steps, then one review of the
whole feature. `workflow.checkpointCommits` is `disabled`: no commits between
steps. `/complete` makes the one feature commit. After each step run
`cd scraper && .venv/bin/pytest`; it must be green before the next step.

## Build steps

- [x] 1. **Records and reading the last file** - in a new module
  `scraper/src/scraper/merge.py`: a frozen `DrinkRecord` dataclass (subclass of
  `Drink`, adding `id`, `first_seen`, `last_seen`), a frozen `DrinksFile`
  (`version`, `fetched`, `drinks: dict[str, DrinkRecord]` keyed by id), and
  `parse_drinks_file(text) -> DrinksFile` with the checks in Data / contracts.
  Done when: `tests/test_merge.py` passes for a valid file and for each error
  case (not JSON, missing or extra key, wrong value type, bad date, duplicate
  id, id that doesn't match `drink_id`, brand missing from `fetched`), and the
  full pytest run is green.
- [x] 2. **Merge** - `merge(old: DrinksFile | None, run: dict[str, Drink],
  fetched: dict[str, str]) -> DrinksFile` (rules below). `version` is carried
  from `old` (or `""` on the first run); 5c sets the build date. Done when:
  tests cover seen again (new values, `first_seen` kept, `last_seen` = fetch
  date), new, not seen (unchanged object), a brand not in this run (untouched,
  its `fetched` kept), the first run (`old` is `None`), a run drink whose brand
  has no fetch date (ValueError), a malformed or earlier fetch date
  (ValueError), and `merge(merge(old, run, f), run, f) == merge(old, run, f)`.
- [x] 3. **Diff** - `diff(old: DrinksFile | None, run: dict[str, Drink],
  fetched: dict[str, str]) -> Diff` with the five lists below, each sorted by
  id so the report is stable. Done when: tests cover each list, a whitespace-only name
  change (same id, listed as a changed `name`), a drink that was already off
  sale and is still not seen (in no list), the first run (all added), and an
  empty diff when merging the same input twice, a fetched brand with no drinks
  (all gone), and a brand not in this run (not gone).
- [x] 4. **Stop reasons** - `stop_reasons(old: DrinksFile | None, diff: Diff)
  -> list[str]`, one readable line per reason (brand, counts, or id + field +
  old -> new). Done when: tests cover exactly 10% (no stop) and just over 10%
  (stop), a brand with no on-sale drinks before (no 10% check), +50% exactly
  (no stop), more than +50% and more than -50% (stop), old 0 -> non-zero
  (stop), null <-> number (no stop), a non-number field change such as `name`
  (no stop), and the first run (no reasons).

## Files / areas

- `scraper/src/scraper/merge.py` (new) - all 5b functions, no file or network
  I/O.
- `scraper/tests/test_merge.py` (new).
- `scraper/src/scraper/build.py` - only if a shared helper must move (for
  example reusing `OVERRIDE_CHECKS`); behavior unchanged, 5a tests stay green.

## Data / contracts

Dates are strings `YYYY-MM-DD` (regex `^\d{4}-\d{2}-\d{2}$` and a real
calendar date). ISO strings compare correctly as text.

**`parse_drinks_file(text)`** - top level is an object with exactly `version`,
`fetched`, `drinks`. `version` is a date. `fetched` maps brand -> date.
`drinks` is a list; each item has exactly the `Drink` fields plus `id`,
`first_seen`, `last_seen`. Field values follow `build.OVERRIDE_CHECKS` (reuse
it), `code` and `brand` are non-empty strings, `id` is a non-empty string equal
to `drink_id(record)`, `first_seen <= last_seen`, and each record's brand is in
`fetched`. Ids are unique. Every error is a `ValueError` naming the file
(`drinks.json`), the record id or index, and the field.

**`merge(old, run, fetched)`** - `run` is `RunResult.drinks` (id -> Drink),
possibly mixing brands. `fetched` is this run's brand -> fetch date and must
contain every brand in `run`. ValueError, never a partial result, when:
a run brand has no fetch date, a date is malformed, or a run fetch date is
earlier than `old.fetched[brand]` (old raw files would move `last_seen` back).
Then, for each id:

- in `run` and in `old`: the run's values, `first_seen` from `old`,
  `last_seen = fetched[brand]`
- in `run` only: `first_seen = last_seen = fetched[brand]`
- in `old` only: the old record, unchanged

Result `fetched` = `old.fetched` updated with this run's `fetched`.

**On sale** (in a given file) = `record.last_seen == file.fetched[record.brand]`.

**`Diff`** (frozen dataclass of ids, each list sorted), comparing `old` with
`run` for the brands in this run's `fetched` (a fetched brand with no drinks
in `run` still counts, so a broken parse shows as all gone). 5c looks up names
in the merged file:

- `added` - ids in `new` that are not in `old`
- `gone` (no longer on sale) - on sale in `old`, brand in this run, id not in `run`
- `back` (back on sale) - in `old` but not on sale there, id in `run`
- `changed` - `Change(id, field, old, new)` for each `Drink` field whose value
  differs for an id in both `old` and `run` (`code` included: same drink, new
  product code)
- `changed_ids` - `ChangedId(brand, code, old_id, new_id)` for each added id whose brand +
  code matches an `old` record that is not in `run` (renamed, or temp fixed
  later)

**`stop_reasons(old, diff)`**:

- 10% rule, per brand in this run: `gone` count > 10% of that brand's on-sale
  count in `old` (strictly greater; no check when that count is 0).
- 50% rule, per `Change` of a number field (`size_ml`, `kcal`, `sugar_g`,
  `carbs_g`, `protein_g`, `fat_g`, `sat_fat_g`, `sodium_mg`, `caffeine_mg`)
  where both values are numbers: stop when `abs(new - old) > 0.5 * abs(old)`.
  So old 0 -> any non-zero stops; null <-> number is listed in `changed` but
  does not stop. Compared as `Decimal(str(value))` so 0.3 -> 0.45 is exactly
  50%, not a float rounding stop.

## Testing

`cd scraper && .venv/bin/pytest`. New `tests/test_merge.py` covers every rule
named in the Done-when lines. Build test drinks with a small `make_drink`
helper like `tests/test_build.py`, and records by adding the three extra
fields. The 117 existing tests stay green. No live data, file writes, or
network in tests.

## Notes for the AI

- Keep `merge.py` pure: text in, objects out. 5c owns every file read and write.
- Ids are opaque: never split or parse them; compare whole strings and use
  `drink_id()` only to check a record's id.
- `__init__.py` exports only Step 2 names today; import 5b names from
  `scraper.merge` in tests, like `test_build.py` does with `scraper.build`.
- Comments in English; a Korean `[주의]` line only for something fragile (none
  expected here).
- The owner asks for line-by-line walkthroughs of new code, so keep functions
  short and names plain.

## Open questions

Defaults are written into this spec; confirm or change them at review.

1. **Id changed by a later temp override** (open since Step 2): default = the
   diff lists it in `changed_ids`, the old record stays as "판매 종료", and the
   owner deletes it from `drinks.json` by hand. No automatic removal.
2. **50% rule edges**: default = old 0 -> non-zero stops (e.g. a tea going from
   0 to 5 kcal), and null <-> number never stops (listed only). The accept
   option in 5c covers real recipe changes.


<!-- blueprint:completion {"schemaVersion":2,"specBytes":8703,"specSha256":"8aa4858108af3017c9c992007de87ff9ccca37f2f13db246544bc5e5588d08cb","branch":"refs/heads/feature/merge-and-diff","head":"10f550f7ac85b7e5c6163b5caadeb00d8a05ed97","baseRef":"refs/heads/main","baseCommit":"10f550f7ac85b7e5c6163b5caadeb00d8a05ed97","sourceTree":"9d68d61f880cf280e458eb13f9ef7444850360fb","landing":"local-merge","absentOptional":[]} -->

## Try it now

Run or do:

```
cd scraper && .venv/bin/python -c "
from scraper import Drink
from scraper.merge import merge, diff, stop_reasons
d = lambda name, code, kcal: Drink(code=code, brand='starbucks', name=name, category='에스프레소', temp='hot', size_label='Tall', size_ml=355, kcal=kcal, sugar_g=None, carbs_g=None, protein_g=None, fat_g=None, sat_fat_g=None, sodium_mg=None, caffeine_mg=None, source_url='u')
old = merge(None, {'starbucks-카페라떼-hot': d('카페 라떼', '1', 180), 'starbucks-겨울음료-hot': d('겨울 음료', '2', 300)}, {'starbucks': '2026-11-27'})
run = {'starbucks-카페라떼-hot': d('카페 라떼', '1', 280)}
new = merge(old, run, {'starbucks': '2026-12-01'})
latte = new.drinks['starbucks-카페라떼-hot']
print(latte.first_seen, latte.last_seen)
result = diff(old, run, {'starbucks': '2026-12-01'})
print(result.gone)
for reason in stop_reasons(old, result): print(reason)
"
```

Expected:

```
2026-11-27 2026-12-01
['starbucks-겨울음료-hot']
starbucks: 1 of 2 on-sale drinks are gone (more than 10%)
starbucks-카페라떼-hot: kcal 180 -> 280 (more than 50%)
```

This proves:

A drink seen again keeps `first_seen` and gets the new `last_seen`, a drink no
longer seen shows as gone, and both stop rules give readable reasons.
