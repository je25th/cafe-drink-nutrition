import json
from dataclasses import asdict

import pytest

from scraper import Drink, drink_id
from scraper.merge import (
    Change,
    ChangedId,
    DrinkRecord,
    DrinksFile,
    diff,
    dump_drinks_file,
    merge,
    parse_drinks_file,
    stop_reasons,
)

OLD_DAY = "2026-11-27"
NEW_DAY = "2026-12-01"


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


def make_record(drink=None, first_seen=OLD_DAY, last_seen=OLD_DAY, **changes):
    drink = drink or make_drink(**changes)
    return DrinkRecord(
        **asdict(drink), id=drink_id(drink), first_seen=first_seen, last_seen=last_seen
    )


def make_file(*records, fetched=None):
    return DrinksFile(
        version=OLD_DAY,
        fetched=fetched if fetched is not None else {"starbucks": OLD_DAY},
        drinks={r.id: r for r in records},
    )


def by_id(*drinks):
    return {drink_id(d): d for d in drinks}


def file_text(records=None, **top):
    data = {
        "version": OLD_DAY,
        "fetched": {"starbucks": OLD_DAY},
        "drinks": records if records is not None else [asdict(make_record())],
    }
    data.update(top)
    return json.dumps(data, ensure_ascii=False)


# parse_drinks_file


def test_parse_drinks_file():
    record = make_record(first_seen="2026-11-20")
    result = parse_drinks_file(file_text([asdict(record)]))
    assert result == DrinksFile(OLD_DAY, {"starbucks": OLD_DAY}, {record.id: record})


def test_parse_drinks_file_empty_list():
    assert parse_drinks_file(file_text([])).drinks == {}


@pytest.mark.parametrize(
    "text, message",
    [
        ("{", "not JSON"),
        ("[]", "top level"),
        (json.dumps({"version": OLD_DAY, "drinks": []}), "top level"),
        (file_text(extra=1), "top level"),
        (file_text(version="2026-12-1"), "version"),
        (file_text(fetched=[]), "fetched: not an object"),
        (file_text(fetched={"starbucks": "2026-02-30"}), "fetched starbucks"),
        (file_text(drinks={}), "drinks: not a list"),
    ],
)
def test_parse_drinks_file_top_level_errors(text, message):
    with pytest.raises(ValueError, match=message):
        parse_drinks_file(text)


def broken_record(**changes):
    item = asdict(make_record())
    for key, value in changes.items():
        if value is ...:
            del item[key]
        else:
            item[key] = value
    return item


@pytest.mark.parametrize(
    "item, message",
    [
        ("x", r"drinks\[0\]: not an object"),
        (broken_record(kcal=...), "missing kcal"),
        (broken_record(note="x"), "unknown note"),
        (broken_record(kcal="10"), "kcal must be a number or null"),
        (broken_record(size_ml=355.5), "size_ml must be an integer or null"),
        (broken_record(temp="warm"), "temp must be"),
        (broken_record(code=""), "code must be a non-empty string"),
        (broken_record(last_seen="2026/11/27"), "last_seen must be a date"),
        (broken_record(id="starbucks-아메리카노-hot"), "doesn't match drink_id"),
        (broken_record(first_seen="2026-11-28"), "first_seen 2026-11-28 is after"),
        (broken_record(brand="compose", id="compose-카페아메리카노-hot"), "compose has no fetched"),
    ],
)
def test_parse_drinks_file_record_errors(item, message):
    with pytest.raises(ValueError, match=message):
        parse_drinks_file(file_text([item]))


def test_parse_drinks_file_error_names_the_record():
    with pytest.raises(ValueError, match=r"drinks\[0\] starbucks-카페아메리카노-hot: kcal"):
        parse_drinks_file(file_text([broken_record(kcal="10")]))


def test_parse_drinks_file_duplicate_id():
    item = asdict(make_record())
    with pytest.raises(ValueError, match="duplicate id starbucks-카페아메리카노-hot"):
        parse_drinks_file(file_text([item, item]))


# dump_drinks_file


def test_dump_drinks_file_round_trip():
    file = make_file(
        make_record(first_seen="2026-11-20"),
        make_record(name="카페 라떼", code="2", sugar_g=None, fat_g=2.5),
    )
    assert parse_drinks_file(dump_drinks_file(file)) == file


def test_dump_drinks_file_is_stable_whatever_the_order():
    a = make_record(name="가", code="1")
    b = make_record(name="나", code="2")
    fetched = {"starbucks": OLD_DAY, "compose": OLD_DAY}
    one = DrinksFile(OLD_DAY, fetched, {a.id: a, b.id: b})
    two = DrinksFile(OLD_DAY, dict(reversed(fetched.items())), {b.id: b, a.id: a})
    assert dump_drinks_file(one) == dump_drinks_file(two)


def test_dump_drinks_file_layout():
    text = dump_drinks_file(make_file(make_record()))
    assert "카페 아메리카노" in text
    assert text.endswith("}\n") and not text.endswith("\n\n")
    data = json.loads(text)
    assert list(data) == ["version", "fetched", "drinks"]
    record_keys = list(data["drinks"][0])
    assert record_keys[0] == "id"
    assert record_keys[-2:] == ["first_seen", "last_seen"]


# merge


def test_merge_seen_again_gets_new_values_and_keeps_first_seen():
    old = make_file(make_record(first_seen="2026-11-20", kcal=10))
    drink = make_drink(kcal=15)
    result = merge(old, by_id(drink), {"starbucks": NEW_DAY})
    assert result.drinks == {
        drink_id(drink): make_record(drink, first_seen="2026-11-20", last_seen=NEW_DAY)
    }
    assert result.fetched == {"starbucks": NEW_DAY}
    assert result.version == OLD_DAY


def test_merge_new_drink():
    drink = make_drink(name="카페 라떼", code="2")
    result = merge(make_file(), by_id(drink), {"starbucks": NEW_DAY})
    assert result.drinks == {
        drink_id(drink): make_record(drink, first_seen=NEW_DAY, last_seen=NEW_DAY)
    }


def test_merge_not_seen_is_kept_unchanged():
    kept = make_record(name="겨울 음료", code="3")
    result = merge(make_file(kept), {}, {"starbucks": NEW_DAY})
    assert result.drinks[kept.id] is kept


def test_merge_brand_not_in_run_is_untouched():
    compose = make_record(brand="compose", code="c1")
    old = make_file(compose, fetched={"starbucks": OLD_DAY, "compose": "2026-11-25"})
    result = merge(old, by_id(make_drink()), {"starbucks": NEW_DAY})
    assert result.drinks[compose.id] is compose
    assert result.fetched == {"starbucks": NEW_DAY, "compose": "2026-11-25"}


def test_merge_first_run():
    drink = make_drink()
    result = merge(None, by_id(drink), {"starbucks": NEW_DAY})
    assert result == DrinksFile(
        "", {"starbucks": NEW_DAY}, {drink_id(drink): make_record(drink, NEW_DAY, NEW_DAY)}
    )


def test_merge_run_brand_without_fetch_date():
    drink = make_drink(brand="compose")
    with pytest.raises(ValueError, match="no fetch date for compose"):
        merge(None, by_id(drink), {"starbucks": NEW_DAY})


def test_merge_bad_fetch_date():
    with pytest.raises(ValueError, match="fetch date for starbucks: must be a date"):
        merge(None, {}, {"starbucks": "2026-12-1"})


def test_merge_earlier_fetch_date():
    with pytest.raises(ValueError, match="2026-11-01 is earlier than drinks.json's 2026-11-27"):
        merge(make_file(), {}, {"starbucks": "2026-11-01"})


def test_merge_same_fetch_date_is_allowed():
    result = merge(make_file(make_record()), by_id(make_drink()), {"starbucks": OLD_DAY})
    assert result == make_file(make_record())


def test_merge_twice_changes_nothing():
    old = make_file(
        make_record(first_seen="2026-11-20"),
        make_record(name="겨울 음료", code="3"),
    )
    run = by_id(make_drink(kcal=15), make_drink(name="카페 라떼", code="2"))
    fetched = {"starbucks": NEW_DAY}
    once = merge(old, run, fetched)
    assert merge(once, run, fetched) == once


# diff


def test_diff_lists():
    stays = make_record(name="카페 라떼", code="2", kcal=100)
    leaves = make_record(name="겨울 음료", code="3")
    returns = make_record(name="여름 음료", code="4", first_seen="2026-06-01", last_seen="2026-08-01")
    old = make_file(stays, leaves, returns)
    new_drink = make_drink(name="봄 음료", code="5")
    run = by_id(
        make_drink(name="카페 라떼", code="2", kcal=120),
        make_drink(name="여름 음료", code="4"),
        new_drink,
    )
    result = diff(old, run, {"starbucks": NEW_DAY})
    assert result.added == [drink_id(new_drink)]
    assert result.gone == [leaves.id]
    assert result.back == [returns.id]
    assert result.changed == [Change(stays.id, "kcal", 100, 120)]
    assert result.changed_ids == []


def test_diff_already_off_sale_and_still_not_seen():
    off = make_record(first_seen="2026-06-01", last_seen="2026-08-01")
    result = diff(make_file(off), {}, {"starbucks": NEW_DAY})
    assert result == diff(None, {}, {"starbucks": NEW_DAY})


def test_diff_whitespace_name_change_is_a_change_not_a_new_drink():
    old = make_file(make_record(name="카페 아메리카노"))
    run = by_id(make_drink(name="카페아메리카노"))
    result = diff(old, run, {"starbucks": NEW_DAY})
    assert result.added == []
    assert result.changed == [
        Change("starbucks-카페아메리카노-hot", "name", "카페 아메리카노", "카페아메리카노")
    ]


def test_diff_new_code_for_the_same_drink_is_a_change():
    old = make_file(make_record(code="1"))
    result = diff(old, by_id(make_drink(code="9")), {"starbucks": NEW_DAY})
    assert result.changed == [Change("starbucks-카페아메리카노-hot", "code", "1", "9")]
    assert result.changed_ids == []


def test_diff_changed_ids():
    before = make_record(name="피넛 크림 쿠키 아인슈페너", temp=None, code="7")
    after = make_drink(name="피넛 크림 쿠키 아인슈페너", temp="hot", code="7")
    result = diff(make_file(before), by_id(after), {"starbucks": NEW_DAY})
    assert result.changed_ids == [ChangedId("starbucks", "7", before.id, drink_id(after))]
    assert result.added == [drink_id(after)]
    assert result.gone == [before.id]


def test_diff_same_code_still_seen_is_not_a_changed_id():
    # A brand reused a code: both drinks are in this run, so nothing was renamed.
    old = make_file(make_record(code="7"))
    run = by_id(make_drink(code="7"), make_drink(name="새 음료", code="7"))
    assert diff(old, run, {"starbucks": NEW_DAY}).changed_ids == []


def test_diff_brand_not_in_run_is_not_gone():
    compose = make_record(brand="compose", code="c1")
    old = make_file(compose, fetched={"starbucks": OLD_DAY, "compose": OLD_DAY})
    assert diff(old, {}, {"starbucks": NEW_DAY}).gone == []


def test_diff_fetched_brand_with_no_drinks_is_all_gone():
    old = make_file(make_record())
    assert diff(old, {}, {"starbucks": NEW_DAY}).gone == [make_record().id]


def test_diff_first_run():
    run = by_id(make_drink(), make_drink(name="카페 라떼", code="2"))
    result = diff(None, run, {"starbucks": NEW_DAY})
    assert result.added == sorted(run)
    assert result.gone == result.back == result.changed == result.changed_ids == []


def test_diff_after_merging_the_same_input_twice_is_empty():
    run = by_id(make_drink(), make_drink(name="카페 라떼", code="2"))
    fetched = {"starbucks": NEW_DAY}
    once = merge(make_file(make_record(kcal=5)), run, fetched)
    result = diff(once, run, fetched)
    assert result.added == result.gone == result.back == result.changed == []


# stop_reasons


def on_sale_file(count):
    return make_file(*(make_record(name=f"음료 {i}", code=str(i)) for i in range(count)))


def gone_diff(old, seen):
    run = {id_: old.drinks[id_] for id_ in list(old.drinks)[:seen]}
    return diff(old, run, {"starbucks": NEW_DAY})


def test_stop_reasons_exactly_10_percent_gone_is_fine():
    old = on_sale_file(10)
    assert stop_reasons(old, gone_diff(old, 9)) == []


def test_stop_reasons_more_than_10_percent_gone():
    old = on_sale_file(19)
    assert stop_reasons(old, gone_diff(old, 17)) == [
        "starbucks: 2 of 19 on-sale drinks are gone (more than 10%)"
    ]


def test_stop_reasons_ignores_drinks_already_off_sale():
    old = make_file(make_record(last_seen="2026-08-01", first_seen="2026-06-01"))
    assert stop_reasons(old, diff(old, {}, {"starbucks": NEW_DAY})) == []


def change_reasons(field, before, after):
    old = make_file(make_record(**{field: before}))
    result = diff(old, by_id(make_drink(**{field: after})), {"starbucks": NEW_DAY})
    return stop_reasons(old, result)


@pytest.mark.parametrize(
    "field, before, after",
    [
        ("kcal", 100, 150),
        ("kcal", 100, 50),
        ("sat_fat_g", 0.3, 0.45),
        ("sugar_g", None, 10),
        ("sugar_g", 10, None),
        ("name", "카페 아메리카노", "카페아메리카노"),
    ],
)
def test_stop_reasons_no_stop_for_change(field, before, after):
    assert change_reasons(field, before, after) == []


@pytest.mark.parametrize(
    "field, before, after",
    [
        ("kcal", 100, 151),
        ("kcal", 100, 49),
        ("kcal", 0, 5),
        ("size_ml", 355, 887),
        ("caffeine_mg", 150, 0),
    ],
)
def test_stop_reasons_stop_for_change(field, before, after):
    assert change_reasons(field, before, after) == [
        f"starbucks-카페아메리카노-hot: {field} {before} -> {after} (more than 50%)"
    ]


def test_stop_reasons_first_run():
    run = by_id(make_drink())
    assert stop_reasons(None, diff(None, run, {"starbucks": NEW_DAY})) == []
