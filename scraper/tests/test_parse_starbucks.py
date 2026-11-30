import json
from pathlib import Path

import pytest

from scraper import Drink
from scraper.parse_starbucks import parse_starbucks, starbucks_temp

COLD_BREW_FILE = Path(__file__).parent / "fixtures" / "starbucks" / "W0000171.json"


@pytest.fixture
def cold_brew():
    return parse_starbucks(COLD_BREW_FILE.read_bytes(), "W0000171")


def item(**changes):
    values = dict(
        product_CD="9200000000001",
        product_NM="카페 아메리카노",
        kcal="10",
        sugars="0",
        chabo="2",
        protein="1",
        fat="0",
        sat_FAT="0",
        sodium="5",
        caffeine="150",
    )
    values.update(changes)
    return values


def raw(*items):
    return json.dumps({"list": list(items)}, ensure_ascii=False)


@pytest.mark.parametrize(
    ("name", "code", "expected"),
    [
        ("아이스 카페 아메리카노", "W0000003", "iced"),
        ("복숭아 아이스 티", "W0000075", "iced"),
        ("플러피 판다 아이스 초콜릿", "W0000053", "iced"),
        ("플러피 판다 핫 초콜릿", "W0000053", "hot"),
        ("핫 아이스 무언가", "W0000053", None),
        ("콜드 브루", "W0000171", "iced"),
        ("자바 칩 프라푸치노", "W0000004", "iced"),
        ("망고 바나나 블렌디드", "W0000005", "iced"),
        ("쿨 라임 피지오", "W0000061", "iced"),
        ("핑크 피치 리프레셔", "W0000422", "iced"),
        ("제주 오션 파인애플 피지오", "W0000053", "iced"),
        ("카페 아메리카노", "W0000003", None),
        ("망고주스 190ML", "W0000062", None),
    ],
)
def test_starbucks_temp(name, code, expected):
    assert starbucks_temp(name, code) == expected


def test_parses_cold_brew_fixture(cold_brew):
    assert len(cold_brew) == 22
    assert cold_brew[0] == Drink(
        code="9200000002487",
        brand="starbucks",
        name="나이트로 바닐라 크림",
        category="콜드 브루",
        temp="iced",
        size_label="Tall",
        size_ml=355,
        kcal=80,
        sugar_g=10,
        carbs_g=10,
        protein_g=1,
        fat_g=2.7,
        sat_fat_g=2,
        sodium_mg=40,
        caffeine_mg=232,
        source_url="https://www.starbucks.co.kr/menu/drink_view.do?product_cd=9200000002487",
    )


def test_cold_brew_fixture_common_values(cold_brew):
    assert {d.brand for d in cold_brew} == {"starbucks"}
    assert {d.category for d in cold_brew} == {"콜드 브루"}
    assert {d.temp for d in cold_brew} == {"iced"}
    assert {(d.size_label, d.size_ml) for d in cold_brew} == {("Tall", 355)}
    assert len({d.code for d in cold_brew}) == 22


def test_keeps_both_same_name_cold_brews(cold_brew):
    codes = [d.code for d in cold_brew if d.name == "콜드 브루"]
    assert codes == ["9200000004770", "9200000000038"]


def test_leading_dot_number(cold_brew):
    oat = next(d for d in cold_brew if d.name == "오트 콜드 브루")
    assert oat.sat_fat_g == 0.3


def test_empty_values_are_none():
    empty = {field: "" for field in ["kcal", "sugars", "chabo", "protein", "fat", "sat_FAT", "sodium", "caffeine"]}
    [drink] = parse_starbucks(raw(item(product_NM="에스프레소 플라이트", **empty)), "W0000003")
    assert drink.kcal is None
    assert drink.sugar_g is None
    assert drink.caffeine_mg is None


def test_strips_name_and_accepts_str_or_bytes():
    text = raw(item(product_NM="브루드 커피 "))
    assert parse_starbucks(text, "W0000060") == parse_starbucks(text.encode(), "W0000060")
    assert parse_starbucks(text, "W0000060")[0].name == "브루드 커피"


def test_empty_list():
    assert parse_starbucks('{"list": []}', "W0000003") == []


@pytest.mark.parametrize(
    ("body", "code", "message"),
    [
        (raw(item()), "W0000001", "starbucks W0000001: unknown category code"),
        ("not json", "W0000003", "starbucks W0000003: not JSON"),
        ('{"items": []}', "W0000003", 'starbucks W0000003: no "list" array'),
        ("[]", "W0000003", 'starbucks W0000003: no "list" array'),
        ('{"list": ["x"]}', "W0000003", "starbucks W0000003 item 0: not an object"),
        (
            raw(item(), {k: v for k, v in item(product_CD="9200000000002").items() if k != "sugars"}),
            "W0000003",
            r"starbucks W0000003 item 1 \(9200000000002\): missing sugars",
        ),
        (
            raw({k: v for k, v in item().items() if k != "product_CD"}),
            "W0000003",
            "starbucks W0000003 item 0: missing product_CD",
        ),
        (raw(item(product_CD=" ")), "W0000003", "starbucks W0000003 item 0: empty product_CD"),
        (
            raw(item(product_NM="  ")),
            "W0000003",
            r"starbucks W0000003 item 0 \(9200000000001\): empty name",
        ),
        (
            raw(item(kcal="80kcal")),
            "W0000003",
            r"starbucks W0000003 item 0 \(9200000000001\) kcal: not a number: '80kcal'",
        ),
        (
            raw(item(caffeine=150)),
            "W0000003",
            r"starbucks W0000003 item 0 \(9200000000001\) caffeine: not a string: 150",
        ),
    ],
)
def test_errors(body, code, message):
    with pytest.raises(ValueError, match=f"^{message}"):
        parse_starbucks(body, code)
