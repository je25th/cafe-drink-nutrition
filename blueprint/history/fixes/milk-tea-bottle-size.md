# Fix: Milk tea bottle size

**Type:** Fix
**Status:** verified
**Branch:** fix/milk-tea-bottle-size

## The problem

`스타벅스 클래식 밀크티 보틀` (Starbucks code `9200000004942`, 455 kcal) is a
bottled drink, but the Starbucks parser gives every drink Tall/355ml, so
`drinks.json` showed it as Tall 355ml.

## The fix

One entry in `scraper/overrides.json`: `9200000004942` → `size_label`
`Bottle`, `size_ml` 500. The owner checked the size; `Bottle` matches the other
bottle (시그니처 더 블랙 콜드 브루, Bottle/500). No code change.

## Build steps

- [x] 1. **Override** - add the entry. Done when: the build report has no
  unmatched overrides, `drinks.json` has `Bottle`/500 for this drink, and the
  rebuild doesn't stop (355 -> 500 is a 41% change, under the 50% rule).

## Verify

- `cd scraper && .venv/bin/pytest`: 192 passed.
- `.venv/bin/python -m scraper.build_drinks`: exit 0, 213 drinks, 0 unmatched
  overrides, 0 stop reasons. `drinks.json` has
  `starbucks-스타벅스클래식밀크티보틀` as `Bottle`/500. (The local file had
  already been rebuilt with this override, so the report showed 0 changed
  values.)


<!-- blueprint:completion {"schemaVersion":2,"specBytes":1161,"specSha256":"51319c3d50d5cf35500cdb9ee072825d09e69ec87571881a03ec0f6c649c74d4","branch":"refs/heads/fix/milk-tea-bottle-size","head":"b8dc1f673af7332d5ddf76968e8ddeb342b66654","baseRef":"refs/heads/main","baseCommit":"b8dc1f673af7332d5ddf76968e8ddeb342b66654","sourceTree":"71c0bcac32290babf9ad3676a8ce59e7ed163e78","landing":"local-merge","absentOptional":[]} -->

## Try it now

Run or do:

```
python3 -c "import json; r = [x for x in json.load(open('web/public/drinks.json'))['drinks'] if x['code'] == '9200000004942'][0]; print(r['name'], r['size_label'], r['size_ml'])"
```

Expected:

```
스타벅스 클래식 밀크티 보틀 Bottle 500
```

This proves:

The override reached the built `drinks.json`: the milk tea bottle is no longer
Tall/355.
