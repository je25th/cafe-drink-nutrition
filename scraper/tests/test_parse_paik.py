from pathlib import Path

import pytest

from scraper import Drink
from scraper.parse_paik import clean_name, paik_temp, parse_paik

FIXTURES = Path(__file__).parent / "fixtures" / "paik"


@pytest.fixture
def coffee():
    return parse_paik((FIXTURES / "menu_coffee.html").read_bytes(), "menu_coffee")


def page(*items: str, lists: int = 1) -> str:
    menu_list = f'<div class="menu_list clear"><ul>{"".join(items)}</ul></div>'
    return f"<html><body>{menu_list * lists}</body></html>"


def item(name: str = "카페라떼 (HOT)", rows: str = "<li><div>칼로리</div><div>100</div></li>") -> str:
    return (
        f'<li><p class="menu_tit">{name}</p>'
        '<p class="menu_ingredient_basis">※ 컵용량 : 660ml</p>'
        f'<ul class="ingredient_table">{rows}</ul></li>'
    )


def row(label: str, value: str) -> str:
    return f"<li><div>{label}</div><div>{value}</div></li>"


def test_parses_the_coffee_fixture(coffee):
    assert [d.code for d in coffee.drinks] == [
        "시그니처딥크림라떼(HOT)",
        "챔피언스블랙벨벳라떼ICED",
        "디카페인더블에스프레소",
        "아이스티샷추가(아샷추)",
        "콜드브루오리지널커피원액",
    ]
    assert coffee.drinks[0] == Drink(
        code="시그니처딥크림라떼(HOT)",
        brand="paik",
        name="시그니처 딥크림라떼",
        category="커피",
        temp="hot",
        size_label=None,
        size_ml=510,
        kcal=553.3,
        sugar_g=20.4,
        carbs_g=None,
        protein_g=11.1,
        fat_g=None,
        sat_fat_g=28.5,
        sodium_mg=114.2,
        caffeine_mg=293.6,
        source_url="https://paikdabang.com/menu/menu_coffee/",
    )


def test_spaced_labels_trailing_spaces_and_carbs(coffee):
    drink = coffee.drinks[1]
    assert (drink.name, drink.temp, drink.size_ml) == ("챔피언스 블랙 벨벳 라떼", "iced", 660)
    assert (drink.kcal, drink.carbs_g, drink.protein_g, drink.sugar_g) == (480, 60, 8.3, 45)
    assert drink.caffeine_mg is None  # "-"
    assert drink.sodium_mg is None  # no row


def test_labels_without_units_and_empty_value(coffee):
    drink = coffee.drinks[2]
    assert (drink.kcal, drink.sodium_mg, drink.size_ml) == (5, 3, 60)
    assert drink.caffeine_mg is None  # ""
    assert drink.temp is None


def test_undetected_is_zero_and_listed(coffee):
    assert coffee.drinks[2].sugar_g == 0
    drink = coffee.drinks[3]
    assert (drink.kcal, drink.sugar_g, drink.caffeine_mg) == (90, 0, 0)
    assert coffee.undetected == [
        ("디카페인더블에스프레소", "sugar_g"),
        ("아이스티샷추가(아샷추)", "sugar_g"),
        ("아이스티샷추가(아샷추)", "caffeine_mg"),
    ]


def test_cup_size_without_final_l(coffee):
    assert coffee.drinks[3].size_ml == 510


def test_empty_table_and_no_cup_size(coffee):
    drink = coffee.drinks[4]
    assert drink.size_ml is None
    assert all(getattr(drink, field) is None for field in ("kcal", "sugar_g", "caffeine_mg"))


def test_slider_is_ignored(coffee):
    assert all("슬라이드" not in d.name for d in coffee.drinks)


def test_ccino_and_drink_pages():
    ccino = parse_paik((FIXTURES / "menu_ccino.html").read_bytes(), "menu_ccino")
    assert [(d.name, d.category, d.temp) for d in ccino.drinks] == [("원조빽스치노(BASIC)", "빽스치노", "iced")]
    drinks = parse_paik((FIXTURES / "menu_drink.html").read_text(encoding="utf-8"), "menu_drink")
    assert [(d.name, d.category, d.temp, d.size_ml) for d in drinks.drinks] == [
        ("복숭아 아이스티", "음료", "iced", 660),
        ("포도주스", "음료", None, 990),
    ]
    assert drinks.undetected == []


@pytest.mark.parametrize(
    ("basis", "expected"),
    [
        ("※ 컵용량 : 660ml", 660),
        ("※ 컵용량:990 ml", 990),
        ("※ 컵용량 : 510m", 510),
        ("※ 컵용량 : 약 500ml", None),
        ("※ 컵용량 : 500cc", None),
    ],
)
def test_cup_size_formats(basis, expected):
    html = page(
        f'<li><p class="menu_tit">라떼</p><p class="menu_ingredient_basis">{basis}</p>'
        '<ul class="ingredient_table"></ul></li>'
    )
    assert parse_paik(html, "menu_drink").drinks[0].size_ml == expected


@pytest.mark.parametrize(
    ("name", "slug", "expected"),
    [
        ("시그니처 딥크림라떼 (HOT)", "menu_coffee", "hot"),
        ("바나나 라떼(ICED)", "menu_drink", "iced"),
        ("카페라떼( ICED )", "menu_coffee", "iced"),
        ("챔피언스 블랙 벨벳 라떼 HOT", "menu_coffee", "hot"),
        ("호지차라떼 ICED", "menu_drink", "iced"),
        ("복숭아 아이스티", "menu_drink", "iced"),
        ("핫초코", "menu_drink", "hot"),
        ("아이스 라떼 (HOT)", "menu_coffee", None),
        ("HOT ICED 라떼", "menu_coffee", None),
        ("원조빽스치노(BASIC)", "menu_ccino", "iced"),
        ("포도주스", "menu_drink", None),
        ("SHOTS 라떼", "menu_coffee", None),
        ("HOTTEOK 라떼", "menu_coffee", None),
    ],
)
def test_paik_temp(name, slug, expected):
    assert paik_temp(name, slug) == expected


@pytest.mark.parametrize(
    ("shown", "expected"),
    [
        ("시그니처 딥크림라떼 (HOT)", "시그니처 딥크림라떼"),
        ("바나나 라떼(ICED)", "바나나 라떼"),
        ("카페라떼( ICED )", "카페라떼"),
        ("챔피언스 블랙 벨벳 라떼 HOT", "챔피언스 블랙 벨벳 라떼"),
        ("원조빽스치노(BASIC)", "원조빽스치노(BASIC)"),
        ("아망추 (아이스티 + 망고추가)", "아망추 (아이스티 + 망고추가)"),
        ("SHOTS 라떼", "SHOTS 라떼"),
    ],
)
def test_clean_name(shown, expected):
    assert clean_name(shown) == expected


def test_code_keeps_the_name_as_shown():
    drink = parse_paik(page(item("바나나 라떼 (HOT)")), "menu_drink").drinks[0]
    assert (drink.code, drink.name) == ("바나나라떼(HOT)", "바나나 라떼")


def test_kcal_label_with_unit_and_a_skipped_label():
    rows = row("열량 (kcal)", "100") + row("에리스리톨 (g)", "5")
    assert parse_paik(page(item(rows=rows)), "menu_coffee").drinks[0].kcal == 100


@pytest.mark.parametrize(
    ("html", "slug", "message"),
    [
        (page(item()), "menu_new", "paik menu_new: unknown menu page"),
        ("<html><body></body></html>", "menu_coffee", "expected one menu_list, found 0"),
        (page(item(), lists=2), "menu_coffee", "expected one menu_list, found 2"),
        (page(), "menu_coffee", "paik menu_coffee: 0 drinks"),
        (page(item(), item("  ")), "menu_coffee", "paik menu_coffee drink 1: empty name"),
        (page(item("(HOT)")), "menu_coffee", "drink 0 ((HOT)): empty name without HOT/ICED"),
        (
            page(item(rows=row("지방 (g)", "3"))),
            "menu_coffee",
            "drink 0 (카페라떼(HOT)): unknown nutrition label '지방(g)'",
        ),
        (page(item(rows=row("나트륨 (g)", "3"))), "menu_coffee", "'나트륨(g)' is not in mg"),
        (
            page(item(rows=row("칼로리", "1") + row("열량 (kcal)", "2"))),
            "menu_coffee",
            "kcal appears twice",
        ),
        (
            page(item(rows=row("당류 (g)", "약 3"))),
            "menu_coffee",
            "drink 0 (카페라떼(HOT)) 당류(g): not a number: '약 3'",
        ),
        (
            page(item(rows="<li><div>칼로리</div></li>")),
            "menu_coffee",
            "a nutrition row is not a label and a value",
        ),
    ],
)
def test_errors(html, slug, message):
    with pytest.raises(ValueError) as error:
        parse_paik(html, slug)
    assert message in str(error.value)
