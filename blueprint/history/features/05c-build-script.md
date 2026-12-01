# Feature: Build script

**From build-plan:** feature 5c
**Build attempt:** 1
**Branch:** feature/build-script
**Status:** verified

## Goal

One command turns the local raw files into `web/public/drinks.json`:
read each brand's raw files → parse → 5a `prepare_run` → 5b `merge`, `diff`,
`stop_reasons` → write the file, and print a report to review. The script
never writes when a check fails, and an `--accept` option writes a stopped
diff after the owner has reviewed it. Then fill `scraper/overrides.json` and do
the first real run.

## In scope

- `dump_drinks_file`: the exact JSON text of `drinks.json` (the inverse of 5b's
  `parse_drinks_file`).
- Reading Starbucks' raw folder: the 10 category files and `fetched_at.txt`.
- The report: drinks with `temp: null`, hot/iced set from a same-name pair,
  drinks left out without kcal, sugar warnings, overrides that matched nothing,
  changed ids, and the diff (added, no longer on sale, back on sale, changed),
  plus the stop reasons.
- The script `python -m scraper.build_drinks [--accept]`: version = build date,
  `fetched` from each brand's `fetched_at.txt`, atomic write, exit codes.
- `scraper/overrides.json` for the known non-Tall Starbucks drinks.
- The first real run, and the build command in `AGENTS.md` Commands.

## Out of scope

- Fetching (run `python -m scraper.fetch_starbucks` by hand first; this script
  only reads `scraper/raw/`).
- Compose (Step 6b adds its reader to this script).
- Reading sizes from drink pages. Sizes stay hand-fixed in `overrides.json`
  (261201 decision); drinks that are Short/Grande/Venti but not yet known stay
  Tall/355 until someone adds an override.
- The web app reading `drinks.json` (Step 8), deploying (Step 13).
- Deleting old records after an id change (by hand, 5b decision).

## Build loop

`workflow.stepReview` is `feature`: build all steps, then one review of the
whole feature. `workflow.checkpointCommits` is `disabled`: no commits between
steps. `/complete` makes the one feature commit. After each step run
`cd scraper && .venv/bin/pytest`; it must be green before the next step.

## Build steps

- [x] 1. **Write format** - `dump_drinks_file(file: DrinksFile) -> str` in
  `scraper/src/scraper/merge.py`, next to `parse_drinks_file` (format in Data /
  contracts). Done when: tests show `parse_drinks_file(dump_drinks_file(f)) ==
  f`, the same file always gives the same text whatever the dict order, Korean
  is written as-is (not `\uXXXX`), and the text ends with one newline.
- [x] 2. **Report** - a pure `format_report(...) -> str` in a new module
  `scraper/src/scraper/build_drinks.py` that turns `RunResult`, `Diff`, the
  stop reasons and "first build or not" into the report text (layout in Data /
  contracts). Done when: tests cover every section with entries, an empty
  section shown as `none`, the first build showing only the added count, and
  the stop reasons block.
- [x] 3. **Script** - in `build_drinks.py`: `read_starbucks(raw_dir) ->
  tuple[list[Drink], str]`, `run(raw_dir, overrides_path, out_path, today,
  accept) -> int` (paths and `today` passed in so tests use `tmp_path`), and
  `main()` with `argparse` for `--accept`. Done when: tests with raw files in
  `tmp_path` (the committed cold brew fixture plus `{"list": []}` for the other
  9 categories) show: the first build writes the file and returns 0; a second
  run with the same inputs and date leaves the bytes unchanged; a stopped diff
  returns 1 and leaves the old file byte-for-byte, and `accept=True` writes it;
  a duplicate id, a bad override, a malformed old `drinks.json`, a missing
  category file or `fetched_at.txt` each return 1 with a message naming the
  file and write nothing.
- [x] 4. **Overrides and first real run** - write `scraper/overrides.json`
  (entries in Data / contracts); ignore `web/public/drinks.json` in git (Open
  question 1); add the build command to `AGENTS.md` Commands. Run
  `.venv/bin/python -m scraper.build_drinks` on the 261127 raw files. Done
  when: the run writes `web/public/drinks.json`; the report lists the drinks
  with `temp: null` (the bottled juices among them), `drinks.json` has the
  override sizes, and the report has no unmatched overrides; no duplicate ids; running it again the same day leaves
  the file unchanged (`shasum` before and after); `pytest` is green.

## Files / areas

- `scraper/src/scraper/merge.py` - add `dump_drinks_file`.
- `scraper/src/scraper/build_drinks.py` (new) - raw reading, report, script.
  A separate module, because `merge.py` imports `build.py`, so a script inside
  `build.py` would import in a circle.
- `scraper/tests/test_merge.py`, `scraper/tests/test_build_drinks.py` (new).
- `scraper/overrides.json` (new, committed).
- `.gitignore` - `web/public/drinks.json` (Open question 1).
- `AGENTS.md` - one line under Commands → Scraper.

## Data / contracts

**Paths** (from `build_drinks.py`, like `fetch_starbucks.RAW_DIR`):
`scraper/raw/starbucks/`, `scraper/overrides.json`, `web/public/drinks.json`.

**Reading raw** - `read_starbucks(raw_dir)` reads `fetched_at.txt` (stripped)
and `<code>.json` for every code in `fetch_starbucks.CATEGORIES`, parsed with
`parse_starbucks(raw, code)`. A missing file is an error naming its path; other
files in the folder are ignored. The fetch date is checked by 5b's `merge`.

**`drinks.json` text** (`dump_drinks_file`) - `json.dumps(...,
ensure_ascii=False, indent=2)` plus one `\n`. Key order: `version`, `fetched`
(brands sorted), `drinks` (records sorted by id). Each record: `id`, then the
`Drink` fields in dataclass order, then `first_seen`, `last_seen`. Same data,
same bytes.

**`version`** = the build date (`today`, `YYYY-MM-DD`). Rebuilding on the same
raw files the same day gives the same bytes; on a later day only `version`
changes.

**Run order and outcomes** (`run`, returns the exit code):

1. Read overrides (`parse_overrides`), raw files, and the old `drinks.json` if
   it exists (`parse_drinks_file`). Missing old file = first build.
2. `prepare_run` → `merge` → `diff` → `stop_reasons`.
3. Print the report.
4. Stop reasons and no `--accept` → print `Not written. Review the diff, then
   run again with --accept.`, return 1.
5. Otherwise write to a temp file next to `drinks.json`, then `os.replace` it
   (never a half-written file), print `Wrote <path> (<n> drinks)`, return 0.

Any `ValueError` from steps 1-2 (bad override, parse error, duplicate ids,
kcal < 0, bad fetch date, broken old file) prints `Build failed, nothing
written: <message>` to stderr and returns 1. A missing file (`OSError`) is
reported the same way with its path. Other exceptions are not caught.

**Report layout** - plain text, one section per item, a title line with the
count, then one indented line per entry (`<id> (<code>)` plus the detail),
`none` when empty. Sections in this order: temp unknown, hot/iced from a
same-name pair, left out without kcal, sugar warnings, overrides that matched
nothing, changed ids (`<old id> -> <new id> (<code>)`), added, no longer on
sale, back on sale, changed values (`<id>: <field> <old> -> <new>`), then stop
reasons. On the first build the added section shows only the count (all
drinks are new).

**`scraper/overrides.json`** - brand → product code → fields (5a format):

- Trenta twins (887ml): `9200000004770` 콜드 브루, `9200000004769` 아이스 자몽
  허니 블랙 티, `9200000004753` 딸기 아사이 레모네이드 스타벅스 리프레셔,
  `9200000005310` 복숭아 아이스 티 → `name` = the name + ` 트렌타`,
  `size_label` `Trenta`, `size_ml` 887 (renaming removes the duplicate ids).
- MINI: `9200000003655`, `9200000003656`, `9200000003657` → `size_label`
  `MINI`, `size_ml` 709. Not added: none of the three is in the 261127 raw
  files (not in any menu tab), so they would only show as unmatched.
- Bottle: `9200000003661` (시그니처 더 블랙 콜드 브루) → `size_label` `Bottle`,
  `size_ml` 500.
- Bottled juices (`W0000062`): one entry per drink, `size_ml` from the ml in
  its name (e.g. "망고주스 190ML" → 190), `size_label` null. List them from the
  raw file during the step.
- 피넛 크림 쿠키 아인슈페너 needs no override: the same-name pair rule makes
  470 kcal hot and 345 kcal iced.

Each code is confirmed in the raw files before it goes in; the report's
"matched nothing" section must be empty.

## Testing

`cd scraper && .venv/bin/pytest`. New tests: `dump_drinks_file` round trip and
stable text in `test_merge.py`; `format_report` and `run` in
`test_build_drinks.py`, with `tmp_path` for raw files, overrides and output.
No network, no writes outside `tmp_path`. The real run in step 4 is a manual
check, not a test. The 175 existing tests stay green.

## Notes for the AI

- Keep I/O in `build_drinks.py`; `merge.py` and `build.py` stay pure.
- `today` comes in as a parameter (`main` passes `date.today().isoformat()`),
  so tests don't depend on the clock.
- Report and messages in English, like the other scraper output.
- A Korean `[주의]` comment where the script relies on hand upkeep: sizes not in
  `overrides.json` stay Tall/355.
- Real data facts (261201, 215 drinks): 4 Trenta duplicate ids before
  overrides, 2 drinks without kcal (에스프레소 플라이트), 5 sugar warnings,
  about 90 drinks with `temp: null`.
- The owner asks for line-by-line walkthroughs; keep functions short.

## Open questions

Defaults are written into this spec; confirm or change them at review.

1. **Commit `drinks.json`?** The repo is public, and Starbucks' terms forbid
   republishing site content without permission (decide before Step 13).
   Default: add `web/public/drinks.json` to `.gitignore` for now, so the full
   data set isn't published on GitHub yet; the file lives only locally and
   older values aren't kept in git until the publishing decision. The
   alternative is to commit it now as the plan says.
2. **Trenta names**: default `<name> 트렌타` (e.g. "콜드 브루 트렌타"), as in
   the 5a example.

## Results (first real run, 261202, raw from 261127)

- 215 parsed, 213 written, exit 0; same-day rerun: same `shasum`.
- `temp unknown` 86 (12 bottled juices among them); same-name pair 2
  (피넛 크림 쿠키 아인슈페너 470 hot / 345 iced); left out without kcal 2;
  sugar warnings 5; unmatched overrides 0; no duplicate ids.
- Sizes in `drinks.json`: Tall/355 x196, juices 190ml x11 and 100ml x1,
  Trenta/887 x4, Bottle/500 x1.


<!-- blueprint:completion {"schemaVersion":2,"specBytes":10472,"specSha256":"cd8158ac6424a4b2604db603543ed09de4b4ec99050b302f9cb08b2922f4206c","branch":"refs/heads/feature/build-script","head":"fc6fc190539c3b0c04847e29129de70c7ea76247","baseRef":"refs/heads/main","baseCommit":"fc6fc190539c3b0c04847e29129de70c7ea76247","sourceTree":"aca4f4be924a0851f3f7bf26480800465c85e36d","landing":"local-merge","absentOptional":[]} -->

## Try it now

Run or do:

```
cd scraper && .venv/bin/python -m scraper.build_drinks | tail -3
```

Expected:

```
stop reasons: 0
  none
Wrote <project>/web/public/drinks.json (213 drinks)
```

This proves:

The build reads the local raw files, passes every check, and writes 213
drinks to `web/public/drinks.json`.
