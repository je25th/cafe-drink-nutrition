"""Download Paik's (빽다방) drink menu pages, one unmodified HTML file per category.

Run from `scraper/`: `.venv/bin/python -m scraper.fetch_paik`
"""

import re
import sys
import time
from collections.abc import Callable, Iterable
from datetime import date
from pathlib import Path

import requests

from scraper.fetch_common import DELAY_SECONDS, TIMEOUT_SECONDS, USER_AGENT, FetchError

CATEGORIES = {
    "menu_coffee": "커피",
    "menu_ccino": "빽스치노",
    "menu_drink": "음료",
}
# Menu pages that hold no drink of their own: 신메뉴 repeats drinks from the
# pages above, 디저트 is food.
IGNORED = {"menu_new", "menu_dessert"}
MENU_URL = "https://paikdabang.com/menu/{slug}/"
RAW_DIR = Path(__file__).resolve().parents[2] / "raw" / "paik"

# [위험 높음] 빽다방 워드프레스 테마의 HTML 모양을 "글자로 검색"한다.
# 테마가 바뀌면(클래스 이름, 메뉴 링크 주소 등) 바로 깨진다. 깨지면 틀린
# 데이터를 저장하지 않고 "0 drinks" 또는 "could not read the menu list"로
# 멈추므로, 페이지를 보고 아래 두 패턴을 직접 고쳐야 한다.
# menu_tit은 메인 목록에서 음료마다 한 번 나온다(추천 슬라이드는 best_tit).
_DRINK_NAME = re.compile(r'<p class="menu_tit">')
_MENU_LINK = re.compile(r'href="(?:https?://paikdabang\.com)?/menu/(menu_[a-z_]+)/?"')


def drink_count(html: str) -> int:
    """Number of drinks in the main list of one menu page."""
    return len(_DRINK_NAME.findall(html))


def page_menu_slugs(html: str) -> set[str]:
    """Menu page slugs the site menu links to."""
    slugs = set(_MENU_LINK.findall(html))
    if not slugs:
        raise FetchError("paik menu page: could not read the menu list")
    return slugs


def check_categories(page_slugs: set[str], known: Iterable[str]) -> None:
    """Stop when the site menu differs from CATEGORIES plus IGNORED."""
    known = set(known)
    new, gone = sorted(page_slugs - known), sorted(known - page_slugs)
    if new or gone:
        raise FetchError(
            f"paik menu list changed on the site (new: {new}, gone: {gone}); "
            "update CATEGORIES or IGNORED"
        )


def fetch_pages(
    download: Callable[[str], bytes],
    slugs: Iterable[str],
    sleep: Callable[[float], None],
) -> dict[str, bytes]:
    """Download and check every menu page in memory, waiting between requests.

    `download(slug)` raises FetchError on a failed request. The site menu on the
    first page is checked before any further request. Any failure stops the
    whole run, so nothing is saved from a partial download.
    """
    pages: dict[str, bytes] = {}
    for slug in slugs:
        if pages:
            sleep(DELAY_SECONDS)
        try:
            body = download(slug)
            html = body.decode("utf-8", errors="replace")
            if not pages:
                check_categories(page_menu_slugs(html), set(CATEGORIES) | IGNORED)
            if drink_count(html) == 0:
                raise FetchError("0 drinks, the page layout may have changed")
        except FetchError as error:
            raise FetchError(f"paik {slug}: {error}") from error
        pages[slug] = body
    return pages


def save(pages: dict[str, bytes], out_dir: Path, fetched: date) -> None:
    """Write each page as `<slug>.html`, then the fetch date last."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for slug, body in pages.items():
        (out_dir / f"{slug}.html").write_bytes(body)
    (out_dir / "fetched_at.txt").write_text(f"{fetched.isoformat()}\n", encoding="utf-8")


def main() -> int:
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT

    def download(slug: str) -> bytes:
        try:
            response = session.get(MENU_URL.format(slug=slug), timeout=TIMEOUT_SECONDS)
            response.raise_for_status()
        except requests.RequestException as error:
            raise FetchError(str(error)) from error
        return response.content

    try:
        pages = fetch_pages(download, CATEGORIES, time.sleep)
    except FetchError as error:
        print(f"Fetch failed, nothing written: {error}", file=sys.stderr)
        return 1

    save(pages, RAW_DIR, date.today())
    counts = {slug: drink_count(body.decode("utf-8", errors="replace")) for slug, body in pages.items()}
    for slug, count in counts.items():
        print(f"{slug} {CATEGORIES[slug]}: {count} drinks")
    print(f"total: {sum(counts.values())} drinks in {len(counts)} categories")
    return 0


if __name__ == "__main__":
    sys.exit(main())
