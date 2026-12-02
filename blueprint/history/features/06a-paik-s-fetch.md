# Feature: Paik's fetch

**From build-plan:** feature 6a
**Build attempt:** 1
**Branch:** feature/paik-s-fetch
**Status:** verified

## Goal

Download Paik's (빽다방) drink menu pages politely and keep them locally, so the
Step 6b parser and the build can work from files without touching the site again.
One run saves the three drink menu pages (커피, 빽스치노, 음료) unmodified into
`scraper/raw/paik/`, plus the fetch date in `fetched_at.txt`. Step 1 also records
which value becomes the drink's `code`, since the pages show no product id.

This feature replaces the earlier Compose fetch: Compose's server answers our
User-Agent with 403 (261203), so the user moved Compose to Later and Paik's into
v1. The plan, project plan and overview were updated before this spec.

## In scope

- Read Paik's terms of use before the first real run, and stop if they forbid
  automated collection. (robots.txt was already checked, see Step 1 findings.)
- A fetch module `scraper/src/scraper/fetch_paik.py`: GET the three drink category
  pages, 1-2 seconds apart, with the project User-Agent, check each page in memory,
  check the site's menu list for new categories, and only then write the files.
- Tests with a fake HTTP getter and short synthetic HTML (no network, no copies of
  Paik's pages).
- One real run, with drink counts per category printed.
- The `code` rule for Paik's, written down for 6b (see Data / contracts).

## Out of scope

- Parsing drinks, sizes, temps, nutrients into `Drink` (6b).
- Adding Paik's to `build_drinks.py`, `overrides.json` entries, `drinks.json` (6b).
- Extending the hot/iced rule for `(HOT)` / `(ICED)` (6b; overview open question).
- BeautifulSoup as a dependency (6b adds it; the fetch checks pages with plain
  regex).
- The 신메뉴 (`menu_new`) and 디저트 (`menu_dessert`) pages.
- Compose (Later).
- Moving `fetch_starbucks.py` to `fetch_common.py` (user decision 261203: after Paik's 6b is done; until
  then the four values exist in both files).
- Retries, caching, concurrency, scheduling (Later).

## Build loop

Config: `workflow.stepReview` = `feature`, `workflow.checkpointCommits` =
`disabled`. Build all steps, then one review for the whole feature. No checkpoint
commits; `/complete` makes the single feature commit, which also carries the plan,
project plan and overview changes for the brand swap.

## Build steps

- [x] **1. Terms and page check.** Find Paik's terms of use (footer link on
  `https://paikdabang.com/`) and read them for anything about automated access,
  copying or republishing menu data. Confirm on the three saved test pages from
  261203 (in `<scratchpad>`, or one fresh GET of 커피 if they are gone):
  `<p class="menu_tit">` appears once per drink in the main list (the
  "추천메뉴" slider uses `best_tit`, so it is not counted), and the reason the
  커피 page has 96 `menu_tit` but 94 nutrition tables in the list (a drink without
  a table must be noted for 6b). Note whether `menu_new` only repeats drinks from
  the three pages. Record the results under "Step 1 findings".
  **Stop and ask the user** if the terms forbid automated collection, or if
  `menu_tit` does not mark one drink each.
  Done when: the findings hold the terms conclusion with a quote, the marker check,
  the 96/94 explanation and the `menu_new` note.
- [x] **2. Fetch module with tests.** Write `scraper/src/scraper/fetch_paik.py`
  (contract below) and `scraper/tests/test_fetch_paik.py`.
  Done when: `cd scraper && .venv/bin/pytest` passes, including the new tests, and
  no test touches the network.
- [x] **3. Real run.** From `scraper/`, run `.venv/bin/python -m scraper.fetch_paik`.
  Done when: `scraper/raw/paik/` has `menu_coffee.html`, `menu_ccino.html`,
  `menu_drink.html` and a `fetched_at.txt` with today's date; the printed counts
  look right (about 94 / 23 / 127 on 261203; a big change is checked against the
  site); one saved file opened by hand shows a drink's name, 컵용량, kcal and sugar;
  `git status` shows no files under `scraper/raw/`; `pytest` still passes.
- [x] **4. Shared fetch settings (user request 261203).** New
  `scraper/src/scraper/fetch_common.py` holds `USER_AGENT`, `DELAY_SECONDS`,
  `TIMEOUT_SECONDS` and `FetchError`, with the same values as
  `fetch_starbucks.py`. `fetch_paik.py` imports them from there; `fetch_starbucks.py`
  stays unchanged for now. No behavior change.
  Done when: `fetch_paik.py` no longer imports from `scraper.fetch_starbucks`, and
  `cd scraper && .venv/bin/pytest` passes.

## Files / areas

- `scraper/src/scraper/fetch_paik.py` - new.
- `scraper/tests/test_fetch_paik.py` - new.
- `scraper/src/scraper/fetch_common.py` - new (Step 4).
- `scraper/raw/paik/` - created by the real run; gitignored by `scraper/raw/`.
- `blueprint/context/current-feature.md` - Step 1 findings.
- Already changed for the brand swap (uncommitted, land with this feature):
  `blueprint/build-plan.md`, `blueprint/project-plan.md`,
  `blueprint/context/project-overview.md`.

## Data / contracts

Raw files are the input contract for 6b and the build.

- **Directory:** `scraper/raw/paik/` (`Path(__file__).resolve().parents[2] / "raw"
  / "paik"`), created if missing.
- **Page files:** `<slug>.html` for each category slug (`menu_coffee.html`, ...),
  the response body bytes exactly as received. Overwritten on each run. Files of
  slugs no longer in `CATEGORIES` are left alone (same as Starbucks; 6b reads only
  `CATEGORIES`).
- **Date file:** `fetched_at.txt`, local date `YYYY-MM-DD` plus one newline, written
  last.
- **All or nothing:** every page is downloaded and checked in memory first. A failed
  request (connection error, timeout, non-2xx), a page with 0 drinks, or a changed
  category list raises `FetchError` naming the slug and reason; nothing is written
  and the run exits 1. Previous raw files stay.
- **Category list check:** every Paik's page carries the site menu with links
  `/menu/<slug>/`. After the first page is downloaded, read the `menu_[a-z_]+`
  slugs linked under `/menu/` from it. If that set differs from
  `CATEGORIES ∪ IGNORED` (`IGNORED = {"menu_new", "menu_dessert"}`), raise
  `FetchError` naming new and gone slugs, before any further request. No set read
  at all also raises. No extra request is spent on this.
- **`code` for Paik's (user decision 261203, for 6b):** the drink name as shown in
  `<p class="menu_tit">`, with all whitespace removed (e.g. `아메리카노(HOT)`,
  `시그니처딥크림라떼(ICED)`). The pages have no product
  id, no per-drink link or `data-` attribute; English names repeat across HOT and
  ICED (56 duplicates, 26 empty) and image file names repeat (65 duplicates). So
  `overrides.json` keys Paik's drinks by name, and the report's "same code, new id"
  rename detection cannot work for Paik's (a renamed drink shows as one off sale
  plus one added).
- **Module shape** (names may change in implementation if the reason is noted):
  - `CATEGORIES: dict[str, str]` - `menu_coffee` 커피, `menu_ccino` 빽스치노,
    `menu_drink` 음료. `IGNORED`, `MENU_URL = "https://paikdabang.com/menu/{slug}/"`,
    `RAW_DIR`.
  - `USER_AGENT`, `DELAY_SECONDS`, `TIMEOUT_SECONDS`, `FetchError` imported from
    `scraper.fetch_common` (Step 4; `fetch_starbucks.py` keeps its own copy until a
    later change moves it).
  - `drink_count(html: str) -> int` - number of `<p class="menu_tit">` markers.
  - `page_menu_slugs(html: str) -> set[str]` and
    `check_categories(page_slugs, known) -> None`.
  - `fetch_pages(download, slugs, sleep) -> dict[str, bytes]` - `download(slug)`
    returns bytes or raises `FetchError`; `sleep(DELAY_SECONDS)` between requests;
    checks each page (UTF-8 decode for the checks only) and the category list on the
    first page.
  - `save(pages, out_dir, fetched: date) -> None`.
  - `main()` - same shape as `fetch_starbucks.main()`: `requests.Session`, timeout,
    `raise_for_status()`, `requests` errors wrapped in `FetchError`; prints
    `<slug> <name>: <n> drinks` per category and the total; on `FetchError` prints
    `Fetch failed, nothing written: <reason>` to stderr and returns 1.

## Testing

Test command: `cd scraper && .venv/bin/pytest`. New `tests/test_fetch_paik.py`
with a fake `download`, a recording `sleep`, synthetic HTML, and `tmp_path`:

- Every slug is requested once, in order; the result maps each slug to its exact
  bytes; `sleep` is called (slugs - 1) times with a value between 1 and 2.
- `drink_count` counts `menu_tit` markers and ignores `menu_tit2` and `best_tit`.
- `page_menu_slugs` reads the `/menu/<slug>/` links (relative and absolute) and
  raises `FetchError` when there are none; `check_categories` names new and gone
  slugs.
- A failing download, a page with 0 drinks, and a changed category list each raise
  `FetchError` naming the slug, and nothing is written (pre-existing files in
  `tmp_path` unchanged). A changed list stops before the second request.
- `save` writes identical bytes and `fetched_at.txt` == `"2026-12-03\n"` for a fixed
  date, and creates the folder when missing.

`main()` and the real requests are verified by the Step 3 run.

## Notes for the AI

- Follow `fetch_starbucks.py` closely. Differences: GET pages instead of POST, the
  category check reads the first category page instead of a separate list page.
- Korean warning comment (`[위험 높음]`) on the regex markers, as in
  `fetch_starbucks.py`: a theme change on Paik's WordPress site breaks them, and the
  run then stops with 0 drinks or no menu list instead of saving wrong data.
- Raw pages hold descriptions and image links; they stay local. 6b keeps only names
  and numbers.
- 6b heads-up (record, do not act): cup size is in `※ 컵용량 : 660ml` (one drink
  had `510m`, two had none on 261203); the nutrient label order differs between
  drinks, so 6b reads labels, not positions; labels vary in spacing
  (`열량 (kcal)`, `칼로리(kcal)`); temp is `(HOT)` / `(ICED)` or a bare `HOT` / `ICED`
  suffix.
- Use local time for `fetched_at` (`date.today()`), passed into `save`.
- Comments in English, sparse; no em dashes.

### Step 1 findings

Checked 261203 during the brand decision (5 requests in total, 1.5 s apart, with
the project User-Agent):

- **robots.txt** (`https://paikdabang.com/robots.txt`, 200): `User-agent: *`,
  `Disallow: /wp-admin/`, `Allow: /wp-admin/admin-ajax.php`. Menu pages allowed.
- **Access:** home and `/menu/menu_coffee/`, `/menu/menu_ccino/`,
  `/menu/menu_drink/` answer 200 `text/html` to our User-Agent. Plain GET, no
  cookie or JavaScript needed: names, cup size and nutrients are in the HTML.
- **Paging:** none. One page per category.
- **Counts:** nutrition tables in the main list: 커피 94, 빽스치노 23, 음료 127.
- **Menu slugs on the site menu:** `menu_new`, `menu_coffee`, `menu_ccino`,
  `menu_drink`, `menu_dessert`.
- **Nutrients shown:** 열량 (kcal), 카페인 (mg), 나트륨 (mg), 당류 (g), 포화지방 (g),
  단백질 (g). No carbs or total fat.
- **Product code:** none found (see Data / contracts).

Step 1, checked 261203 (2 more requests: `https://www.theborn.co.kr/` and
`/menu/menu_new/`):

- **Terms:** paikdabang.com has no terms-of-use page. Its footer links only
  "개인정보처리방침" (`https://www.theborn.co.kr/agreement/`, the parent company
  THEBORN KOREA), and theborn.co.kr's home page links no terms either. The footer
  says "COPYRIGHTⓒ 2018 THEBORN KOREA INC. ALL RIGHTS RESERVED". Nothing forbids
  automated access; robots.txt allows the menu. Publishing names and numbers is
  decided with Starbucks before Step 13.
- **Marker:** `<p class="menu_tit">` appears only inside the main list
  (`class="menu_list clear"`), once per drink: 커피 96, 빽스치노 23, 음료 127. The
  "추천메뉴" slider uses `best_tit`. No name repeats within or across the three
  pages (names compared with whitespace removed).
- **96 vs 94 on 커피:** two items have no nutrition table: "콜드브루 오리지널
  커피원액" and "콜드브루 디카페인 커피원액" (concentrate products). 6b: they parse
  with `kcal: null` and the build leaves them out and lists them.
- **`menu_new`:** a slider of 15 new items (`best_tit`, no `menu_tit`). Every drink
  in it is also on the three pages; the 5 others are desserts and food (고메버터소금빵,
  떠먹는 티라미수, 씨앗호떡 소프트, 씨앗호떡 요거트아이스크림, 아포가토). Ignoring it loses
  no drink.
- **Step 3 run (261203):** `menu_coffee` 96, `menu_ccino` 23, `menu_drink` 127, total 246
  (커피 counts the two concentrates without a nutrition table). `fetched_at.txt` =
  `2026-12-03`; `git status` shows nothing under `scraper/raw/`.


<!-- blueprint:completion {"schemaVersion":2,"specBytes":12719,"specSha256":"23755cd0ed05e06a2b216505cb313dbf05eb9650819961b0cd2532d896e53ff8","branch":"refs/heads/feature/paik-s-fetch","head":"f8381acd88fe1c1759bd81c74f884b8909265115","baseRef":"refs/heads/main","baseCommit":"f8381acd88fe1c1759bd81c74f884b8909265115","sourceTree":"54a28a20f407beab0a54ecd842a46d04ccbbc440","landing":"local-merge","absentOptional":[]} -->

## Try it now

Run or do:

```
cat scraper/raw/paik/fetched_at.txt && ls scraper/raw/paik
```

Expected:

```
2026-12-03
fetched_at.txt
menu_ccino.html
menu_coffee.html
menu_drink.html
```

This proves:

The real run saved the three Paik's drink menu pages and the fetch date file into
`scraper/raw/paik/`.
