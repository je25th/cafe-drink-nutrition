from datetime import date

import pytest

from scraper.fetch_paik import (
    CATEGORIES,
    IGNORED,
    FetchError,
    check_categories,
    drink_count,
    fetch_pages,
    page_menu_slugs,
    save,
)

SITE_MENU = "".join(
    f'<li><a href="https://paikdabang.com/menu/{slug}/">{slug}</a></li>'
    for slug in [*CATEGORIES, *IGNORED]
)


def page(*names: str, menu: str = SITE_MENU) -> bytes:
    drinks = "".join(
        f'<li><p class="menu_tit">{name}</p><div class="menu_tit2">EN</div></li>'
        for name in names
    )
    return f'<ul>{menu}</ul><div class="menu_list clear"><ul>{drinks}</ul></div>'.encode()


COFFEE = page("아메리카노(HOT)", "아메리카노(ICED)")
CCINO = page("빽스치노")
DRINK = page("복숭아 아이스티")


def fake_download(responses):
    requested = []

    def download(slug):
        requested.append(slug)
        result = responses[slug]
        if isinstance(result, Exception):
            raise result
        return result

    download.requested = requested
    return download


def test_fetch_pages_returns_exact_bytes_per_slug_in_order():
    download = fake_download({"menu_coffee": COFFEE, "menu_ccino": CCINO, "menu_drink": DRINK})

    pages = fetch_pages(download, CATEGORIES, lambda _: None)

    assert pages == {"menu_coffee": COFFEE, "menu_ccino": CCINO, "menu_drink": DRINK}
    assert download.requested == ["menu_coffee", "menu_ccino", "menu_drink"]


def test_fetch_pages_sleeps_between_requests_only():
    waits = []
    download = fake_download({"menu_coffee": COFFEE, "menu_ccino": CCINO, "menu_drink": DRINK})

    fetch_pages(download, CATEGORIES, waits.append)

    assert len(waits) == 2
    assert all(1 <= wait <= 2 for wait in waits)


def test_drink_count_counts_only_main_list_names():
    html = (
        '<p class="best_tit">추천</p>'
        '<p class="menu_tit">A</p><div class="menu_tit2 color-1">A EN</div>'
        '<p class="menu_tit">B</p>'
    )

    assert drink_count(html) == 2
    assert drink_count("<html></html>") == 0


def test_page_menu_slugs_reads_relative_and_absolute_links():
    html = (
        '<a href="/menu/menu_coffee">커피</a>'
        '<a href="https://paikdabang.com/menu/menu_drink/">음료</a>'
        '<link href="https://paikdabang.com/menu/menu_coffee/feed/">'
        '<a href="/store/">매장</a>'
    )

    assert page_menu_slugs(html) == {"menu_coffee", "menu_drink"}


def test_page_menu_slugs_without_links_raises():
    with pytest.raises(FetchError, match="menu list"):
        page_menu_slugs("<html></html>")


def test_check_categories_passes_on_match():
    check_categories({"a", "b"}, ["b", "a"])


def test_check_categories_names_new_and_gone():
    with pytest.raises(FetchError) as caught:
        check_categories({"a", "menu_tea"}, ["a", "b"])

    assert "menu_tea" in str(caught.value)
    assert "'b'" in str(caught.value)


def test_changed_menu_list_stops_before_second_request():
    menu = SITE_MENU + '<a href="/menu/menu_tea/">티</a>'
    download = fake_download({"menu_coffee": page("A", menu=menu), "menu_ccino": CCINO})

    with pytest.raises(FetchError) as caught:
        fetch_pages(download, CATEGORIES, lambda _: None)

    assert "menu_coffee" in str(caught.value)
    assert "menu_tea" in str(caught.value)
    assert download.requested == ["menu_coffee"]


@pytest.mark.parametrize(
    "responses, failing",
    [
        ({"menu_coffee": COFFEE, "menu_ccino": FetchError("503 Server Error")}, "menu_ccino"),
        ({"menu_coffee": COFFEE, "menu_ccino": page()}, "menu_ccino"),
        ({"menu_coffee": b"<html>maintenance</html>"}, "menu_coffee"),
    ],
    ids=["failed request", "0 drinks", "no menu list"],
)
def test_bad_page_raises_and_writes_nothing(tmp_path, responses, failing):
    old = tmp_path / "menu_coffee.html"
    old.write_bytes(b"old")
    (tmp_path / "fetched_at.txt").write_text("2026-11-27\n", encoding="utf-8")

    with pytest.raises(FetchError) as caught:
        pages = fetch_pages(fake_download(responses), CATEGORIES, lambda _: None)
        save(pages, tmp_path, date(2026, 12, 3))

    assert failing in str(caught.value)
    assert old.read_bytes() == b"old"
    assert (tmp_path / "fetched_at.txt").read_text(encoding="utf-8") == "2026-11-27\n"


def test_save_writes_exact_bytes_and_date_last(tmp_path):
    out_dir = tmp_path / "raw" / "paik"

    save({"menu_coffee": COFFEE, "menu_ccino": CCINO}, out_dir, date(2026, 12, 3))

    assert (out_dir / "menu_coffee.html").read_bytes() == COFFEE
    assert (out_dir / "menu_ccino.html").read_bytes() == CCINO
    assert (out_dir / "fetched_at.txt").read_text(encoding="utf-8") == "2026-12-03\n"
