# Fix: Starbucks fetch on shared settings

**Type:** Fix
**Status:** verified
**Branch:** fix/starbucks-fetch-on-shared-settings

## The problem

`scraper/src/scraper/fetch_starbucks.py` still has its own copy of
`USER_AGENT`, `DELAY_SECONDS`, `TIMEOUT_SECONDS` and `FetchError`. The same
values live in `fetch_common.py`, which only `fetch_paik.py` uses. If one copy
changes (for example the User-Agent), the two brands quietly drift apart.
`fetch_common.py`'s docstring still says "fetch_starbucks.py still has its own
copy". This was put off on purpose until Paik's work (6b) was done.

## The fix

- `fetch_starbucks.py` imports the four names from `scraper.fetch_common` and
  drops its own copies, like `fetch_paik.py`. Values are the same, so behavior
  doesn't change: same User-Agent, 1.5s delay, 10s timeout, same error
  messages (they come from the `raise` lines, not from the class).
- Remove the "still has its own copy" line from `fetch_common.py`'s docstring.
- `from scraper.fetch_starbucks import FetchError` keeps working (the module
  imports the name), so the tests don't change.

**Not in this fix.** These are the four shared-code candidates from the 6b
archive's Notes. With two brands, each would add a helper to save one to three
lines per parser, so they are left as they are. Look again when a third brand
is added.

| Candidate | Why it is left |
|---|---|
| "아이스"/"핫" temp signals | One line in each parser; the rules around them differ (Paik's HOT/ICED regex, Starbucks' 피지오 and tabs). |
| Number reading (`to_number` + field in error) | Starbucks also checks the type (JSON); Paik's labels the error by its table label. A shared helper saves about 3 lines. |
| Error-location prefix | An f-string in each parser; a helper would hide what the message says. |
| `read_starbucks` / `read_paik` → `read_brand` | They return different shapes (Paik's adds `undetected`); a shared helper needs a callback and a file extension for about 4 lines each. |

## Build steps

- [x] 1. **Shared settings** - the import change and the docstring line.
  Done when: `grep -nE "^(USER_AGENT|DELAY_SECONDS|TIMEOUT_SECONDS) =|^class FetchError" scraper/src/scraper/fetch_starbucks.py`
  prints nothing, and `cd scraper && .venv/bin/pytest` passes with the same
  test count as before.

## Verify

- `cd scraper && .venv/bin/pytest`: all pass, same count as on `main`.
- `.venv/bin/python -c "import scraper.fetch_starbucks as s, scraper.fetch_common as c; print(s.FetchError is c.FetchError, s.USER_AGENT == c.USER_AGENT)"`
  prints `True True`.
- No network fetch is needed: the requests and their settings are the same.

## Notes for the AI

- **The scraper venv is broken.** `.venv/bin/python3.14` points to
  `/opt/homebrew/opt/python@3.14`, which Homebrew removed (only 3.15 is
  installed now). Before testing, rebuild it with
  `python3 -m venv --clear .venv && .venv/bin/pip install -e '.[dev]'` using a
  3.12+ interpreter. Ask the user first: `pip install` uses the network. The
  rebuild isn't part of the diff (`.venv/` is gitignored).
- Don't touch the parsers or `build_drinks.py` (see "Not in this fix").
- After `/complete`, the memory note "Starbucks shared-code refactor waits for
  Paik's" is done and can be removed.
- The user wants a plain walkthrough of the change at review.


<!-- blueprint:completion {"schemaVersion":2,"specBytes":3326,"specSha256":"905e8027ae939658f8f6271b4e453796206115601967c065f93a7223bf63d258","branch":"refs/heads/fix/starbucks-fetch-on-shared-settings","head":"44b5ca2ba962c5561535e59c4b04419f3956385e","baseRef":"refs/heads/main","baseCommit":"44b5ca2ba962c5561535e59c4b04419f3956385e","sourceTree":"46f26c9dc0622ccca726a5b19997e7277d3aba58","landing":"local-merge","absentOptional":[]} -->
