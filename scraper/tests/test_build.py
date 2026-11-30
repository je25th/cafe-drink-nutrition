import json
from dataclasses import fields

import pytest

from scraper import Drink
from scraper.build import (
    OVERRIDE_CHECKS,
    RunResult,
    apply_overrides,
    assign_ids,
    drop_no_kcal,
    pair_temps,
    parse_overrides,
    prepare_run,
    sugar_warnings,
    validate,
)


def make_drink(**changes):
    values = dict(
        code="9200000000001",
        brand="starbucks",
        name="카페 아메리카노",
        category="에스프레소",
        temp="hot",
        size_label="Tall",
        size_ml=355,
        kcal=10,
        sugar_g=0,
        carbs_g=2,
        protein_g=1,
        fat_g=0,
        sat_fat_g=0,
        sodium_mg=5,
        caffeine_mg=150,
        source_url="https://www.starbucks.co.kr/",
    )
    values.update(changes)
    return Drink(**values)


def overrides_text(entries, brand="starbucks"):
    return json.dumps({brand: entries}, ensure_ascii=False)


# parse_overrides


def test_override_checks_cover_every_field_but_the_key():
    assert set(OVERRIDE_CHECKS) == {f.name for f in fields(Drink)} - {"code", "brand"}


def test_parse_overrides():
    text = overrides_text(
        {
            "9200000004770": {"name": "콜드 브루 트렌타", "size_label": "Trenta", "size_ml": 887},
            "9200000000001": {"temp": None, "kcal": 0, "fat_g": 2.5},
        }
    )
    assert parse_overrides(text) == {
        ("starbucks", "9200000004770"): {
            "name": "콜드 브루 트렌타",
            "size_label": "Trenta",
            "size_ml": 887,
        },
        ("starbucks", "9200000000001"): {"temp": None, "kcal": 0, "fat_g": 2.5},
    }


def test_parse_overrides_empty_file():
    assert parse_overrides("{}") == {}


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("not json", "overrides.json: not JSON"),
        ("[]", "overrides.json: top level is not an object"),
        ('{"starbucks": []}', "overrides.json starbucks: not an object"),
        (overrides_text({"92": "x"}), "overrides.json starbucks 92: not an object"),
        (overrides_text({"92": {}}), "overrides.json starbucks 92: empty entry"),
        (overrides_text({"92": {"size": 887}}), "overrides.json starbucks 92: 'size' can't be overridden"),
        (overrides_text({"92": {"code": "93"}}), "overrides.json starbucks 92: 'code' can't be overridden"),
        (overrides_text({"92": {"brand": "x"}}), "overrides.json starbucks 92: 'brand' can't be overridden"),
        (overrides_text({"92": {"name": " "}}), "overrides.json starbucks 92: name must be a non-empty string"),
        (overrides_text({"92": {"category": None}}), "overrides.json starbucks 92: category must be a non-empty string"),
        (overrides_text({"92": {"source_url": 1}}), "overrides.json starbucks 92: source_url must be a non-empty string"),
        (overrides_text({"92": {"size_label": 1}}), "overrides.json starbucks 92: size_label must be a string or null"),
        (overrides_text({"92": {"temp": "warm"}}), 'overrides.json starbucks 92: temp must be "hot", "iced" or null'),
        (overrides_text({"92": {"size_ml": 887.5}}), "overrides.json starbucks 92: size_ml must be an integer or null"),
        (overrides_text({"92": {"size_ml": True}}), "overrides.json starbucks 92: size_ml must be an integer or null"),
        (overrides_text({"92": {"kcal": "80"}}), "overrides.json starbucks 92: kcal must be a number or null"),
        (overrides_text({"92": {"sugar_g": False}}), "overrides.json starbucks 92: sugar_g must be a number or null"),
        ('{"starbucks": {"92": {"kcal": NaN}}}', "overrides.json starbucks 92: kcal must be a number or null"),
    ],
)
def test_parse_overrides_errors(text, message):
    with pytest.raises(ValueError, match=f"^{message}"):
        parse_overrides(text)


# apply_overrides


def test_apply_overrides():
    a = make_drink(code="1", name="A")
    b = make_drink(code="2", name="B")
    overrides = {
        ("starbucks", "2"): {"name": "B 트렌타", "size_ml": 887},
        ("starbucks", "9"): {"kcal": 1},
        ("compose", "1"): {"kcal": 1},
    }
    drinks, unmatched = apply_overrides([a, b], overrides)
    assert drinks == [a, make_drink(code="2", name="B 트렌타", size_ml=887)]
    assert unmatched == [("compose", "1"), ("starbucks", "9")]


# pair_temps


def test_pair_temps_higher_kcal_is_hot():
    # 피넛 크림 쿠키 아인슈페너: one hot (470 kcal), one iced (345 kcal).
    hot = make_drink(code="9200000007430", name="피넛 크림 쿠키 아인슈페너", temp=None, kcal=470, sugar_g=33)
    iced = make_drink(code="9200000006976", name="피넛 크림 쿠키 아인슈페너", temp=None, kcal=345, sugar_g=24)
    other = make_drink(code="3", temp=None)
    drinks, paired = pair_temps([hot, other, iced])
    expected = [make_drink(**{**vars(hot), "temp": "hot"}), other, make_drink(**{**vars(iced), "temp": "iced"})]
    assert drinks == expected
    assert paired == [expected[0], expected[2]]


def test_pair_temps_sugar_breaks_kcal_tie():
    a = make_drink(code="1", name="라떼", temp=None, kcal=200, sugar_g=10)
    b = make_drink(code="2", name="라떼", temp=None, kcal=200, sugar_g=15)
    drinks, _ = pair_temps([a, b])
    assert [d.temp for d in drinks] == ["iced", "hot"]


@pytest.mark.parametrize(
    ("a", "b"),
    [
        (dict(kcal=200, sugar_g=10), dict(kcal=200, sugar_g=10)),
        (dict(kcal=None, sugar_g=None), dict(kcal=200, sugar_g=10)),
    ],
)
def test_pair_temps_full_tie_stays_none(a, b):
    drinks = [make_drink(code="1", name="라떼", temp=None, **a), make_drink(code="2", name="라떼", temp=None, **b)]
    assert pair_temps(drinks) == (drinks, [])


def test_pair_temps_skips_pair_with_known_temp():
    # Trenta twins: same name, temp already known from the name or category.
    drinks = [
        make_drink(code="1", name="콜드 브루", temp="iced", kcal=5, caffeine_mg=360),
        make_drink(code="2", name="콜드 브루", temp=None, kcal=5),
    ]
    assert pair_temps(drinks) == (drinks, [])


def test_pair_temps_skips_three_same_names():
    drinks = [make_drink(code=str(i), name="라떼", temp=None, kcal=100 + i) for i in range(3)]
    assert pair_temps(drinks) == (drinks, [])


def test_pair_temps_ignores_whitespace_and_other_brands():
    a = make_drink(code="1", name="바닐라 라떼", temp=None, kcal=250)
    b = make_drink(code="2", name="바닐라라떼 ", temp=None, kcal=200)
    c = make_drink(code="3", brand="compose", name="바닐라 라떼", temp=None, kcal=300)
    drinks, paired = pair_temps([a, b, c])
    assert [d.temp for d in drinks] == ["hot", "iced", None]
    assert [d.code for d in paired] == ["1", "2"]


# drop_no_kcal


def test_drop_no_kcal_keeps_zero():
    tea = make_drink(code="1", name="얼 그레이 티", kcal=0)
    flight = make_drink(code="2", name="에스프레소 플라이트", kcal=None)
    latte = make_drink(code="3", name="라떼", kcal=180)
    assert drop_no_kcal([tea, flight, latte]) == ([tea, latte], [flight])


# assign_ids


def test_assign_ids():
    a = make_drink(code="1", name="카페 아메리카노", temp="hot")
    b = make_drink(code="2", name="아이스 카페 아메리카노", temp="iced")
    assert assign_ids([a, b]) == {
        "starbucks-카페아메리카노-hot": a,
        "starbucks-아이스카페아메리카노-iced": b,
    }


def test_assign_ids_lists_every_duplicate():
    drinks = [
        make_drink(code="9200000004770", name="콜드 브루", temp="iced"),
        make_drink(code="9200000000038", name="콜드 브루", temp="iced"),
        make_drink(code="9200000005310", name="복숭아 아이스 티", temp="iced"),
        make_drink(code="9200000005307", name="복숭아 아이스 티", temp="iced"),
        make_drink(code="1", name="라떼"),
    ]
    with pytest.raises(ValueError) as error:
        assign_ids(drinks)
    assert str(error.value) == (
        "duplicate ids (tell them apart in overrides.json):\n"
        "  starbucks-콜드브루-iced: 9200000004770, 9200000000038\n"
        "  starbucks-복숭아아이스티-iced: 9200000005310, 9200000005307"
    )


# validate


def by_id(*drinks):
    return {f"id-{i}": d for i, d in enumerate(drinks)}


@pytest.mark.parametrize(
    "drink",
    [
        make_drink(kcal=0),
        make_drink(kcal=None),
        # Sugar problems are warnings, not stops.
        make_drink(sugar_g=16, carbs_g=0),
    ],
)
def test_validate_passes(drink):
    validate(by_id(drink))


def test_validate_lists_every_problem():
    drinks = by_id(
        make_drink(code="1", name="A", kcal=-1),
        make_drink(code="2", name="OK"),
        make_drink(code="3", name="B", kcal=-0.5),
    )
    with pytest.raises(ValueError) as error:
        validate(drinks)
    assert str(error.value) == (
        "invalid drinks:\n"
        "  starbucks 1 A: kcal -1 < 0\n"
        "  starbucks 3 B: kcal -0.5 < 0"
    )


# sugar_warnings


def test_sugar_warnings():
    # 제주팔삭 & 자몽 허니 블랙 티: 38g sugar = 152 kcal, shown as 140.
    palsak = make_drink(code="1", name="제주팔삭 & 자몽 허니 블랙 티", kcal=140, sugar_g=38, carbs_g=38)
    # 서울 석양 오미자 피지오: 156 vs 155 is rounding, within the 5 kcal slack.
    omija = make_drink(code="2", name="서울 석양 오미자 피지오", kcal=155, sugar_g=39, carbs_g=39)
    edge = make_drink(code="3", name="딱 맞음", kcal=35, sugar_g=10, carbs_g=10)
    unknown = make_drink(code="4", name="모름", kcal=10, sugar_g=None, carbs_g=0)
    tea = make_drink(code="5", name="얼 그레이 티", kcal=0, sugar_g=0, carbs_g=0)
    # Sugar is part of carbs: 16g sugar with 0g carbs is a brand data error.
    fizzio = make_drink(code="6", name="라이트 핑크 자몽 피지오", kcal=70, sugar_g=16, carbs_g=0)
    rounded = make_drink(code="7", name="반올림", kcal=100, sugar_g=6, carbs_g=5)
    carbs_unknown = make_drink(code="8", name="탄수화물 모름", kcal=100, sugar_g=20, carbs_g=None)
    both = make_drink(code="9", name="둘 다", kcal=100, sugar_g=30, carbs_g=20)
    drinks = by_id(palsak, omija, edge, unknown, tea, fizzio, rounded, carbs_unknown, both)
    assert sugar_warnings(drinks) == [
        (palsak, "sugar_g 38 x 4 > kcal 140 + 5"),
        (fizzio, "sugar_g 16 > carbs_g 0 + 1"),
        (both, "sugar_g 30 > carbs_g 20 + 1"),
        (both, "sugar_g 30 x 4 > kcal 100 + 5"),
    ]


# prepare_run


def test_prepare_run_returns_sugar_warnings():
    palsak = make_drink(code="1", name="제주팔삭 & 자몽 허니 블랙 티", kcal=140, sugar_g=38, carbs_g=38)
    fizzio = make_drink(code="3", name="라이트 핑크 자몽 피지오", kcal=70, sugar_g=16, carbs_g=0)
    result = prepare_run([palsak, make_drink(code="2"), fizzio], {})
    # Kept exactly as the brand published them.
    assert result.drinks["starbucks-라이트핑크자몽피지오-hot"] == fizzio
    assert result.sugar_warnings == [
        (palsak, "sugar_g 38 x 4 > kcal 140 + 5"),
        (fizzio, "sugar_g 16 > carbs_g 0 + 1"),
    ]


def test_prepare_run():
    trenta = make_drink(code="9200000004770", name="콜드 브루", temp="iced", kcal=5)
    tall = make_drink(code="9200000000038", name="콜드 브루", temp="iced", kcal=5)
    flight = make_drink(code="5", name="에스프레소 플라이트", kcal=None)
    fixed_kcal = make_drink(code="6", name="스팀 우유", kcal=None)
    hot = make_drink(code="7", name="피넛 라떼", temp=None, kcal=470)
    iced = make_drink(code="8", name="피넛 라떼", temp=None, kcal=345)
    overrides = {
        ("starbucks", "9200000004770"): {"name": "콜드 브루 트렌타", "size_ml": 887},
        ("starbucks", "6"): {"kcal": 120},
        # An override that sets temp wins over the pair rule for that drink.
        ("starbucks", "8"): {"temp": "iced"},
        ("starbucks", "404"): {"kcal": 1},
    }
    result = prepare_run([trenta, tall, flight, fixed_kcal, hot, iced], overrides)
    assert isinstance(result, RunResult)
    assert list(result.drinks) == [
        "starbucks-콜드브루트렌타-iced",
        "starbucks-콜드브루-iced",
        "starbucks-스팀우유-hot",
        "starbucks-피넛라떼",
        "starbucks-피넛라떼-iced",
    ]
    assert result.drinks["starbucks-콜드브루트렌타-iced"].size_ml == 887
    assert result.drinks["starbucks-스팀우유-hot"].kcal == 120
    assert result.unmatched_overrides == [("starbucks", "404")]
    assert result.paired == []
    assert result.dropped == [flight]


def test_prepare_run_pairs_after_overrides():
    a = make_drink(code="1", name="라떼", temp=None, kcal=200)
    b = make_drink(code="2", name="라떼 (오타)", temp=None, kcal=100)
    # The pair only exists after the override fixes the name.
    result = prepare_run([a, b], {("starbucks", "2"): {"name": "라떼"}})
    assert set(result.drinks) == {"starbucks-라떼-hot", "starbucks-라떼-iced"}
    assert [d.code for d in result.paired] == ["1", "2"]


def test_prepare_run_stops_on_invalid_drink():
    with pytest.raises(ValueError, match="^invalid drinks:"):
        prepare_run([make_drink(kcal=-5)], {})
