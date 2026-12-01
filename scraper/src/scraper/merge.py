"""Merge one run into the last drinks.json, and describe what changed."""

import json
import re
from dataclasses import dataclass, fields
from datetime import date
from decimal import Decimal

from scraper.build import OVERRIDE_CHECKS
from scraper.drink import Drink, Number, drink_id

DRINK_FIELDS = [f.name for f in fields(Drink)]
NUMBER_FIELDS = [
    "size_ml",
    "kcal",
    "sugar_g",
    "carbs_g",
    "protein_g",
    "fat_g",
    "sat_fat_g",
    "sodium_mg",
    "caffeine_mg",
]

_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _is_date(value: object) -> bool:
    """A real calendar date written as YYYY-MM-DD."""
    if not isinstance(value, str) or not _DATE.fullmatch(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


_TEXT_CHECK = OVERRIDE_CHECKS["name"]
_DATE_CHECK = (_is_date, "a date YYYY-MM-DD")
RECORD_CHECKS = {
    **OVERRIDE_CHECKS,
    "code": _TEXT_CHECK,
    "brand": _TEXT_CHECK,
    "id": _TEXT_CHECK,
    "first_seen": _DATE_CHECK,
    "last_seen": _DATE_CHECK,
}


@dataclass(frozen=True, kw_only=True)
class DrinkRecord(Drink):
    """One drink in drinks.json: a Drink plus its id and fetch dates."""

    id: str
    first_seen: str
    last_seen: str


@dataclass(frozen=True)
class DrinksFile:
    version: str
    fetched: dict[str, str]
    drinks: dict[str, DrinkRecord]


_EMPTY = DrinksFile(version="", fetched={}, drinks={})


def _on_sale(record: DrinkRecord, file: DrinksFile) -> bool:
    return record.last_seen == file.fetched[record.brand]


def parse_drinks_file(text: str) -> DrinksFile:
    """Read the last drinks.json. ValueError names the record and field."""
    try:
        data = json.loads(text)
    except ValueError:
        raise ValueError("drinks.json: not JSON") from None
    if not isinstance(data, dict) or set(data) != {"version", "fetched", "drinks"}:
        raise ValueError(
            "drinks.json: top level must be an object with version, fetched, drinks"
        )

    if not _is_date(data["version"]):
        raise ValueError(f"drinks.json version: must be a date YYYY-MM-DD, got {data['version']!r}")

    fetched = data["fetched"]
    if not isinstance(fetched, dict):
        raise ValueError("drinks.json fetched: not an object")
    for brand, day in fetched.items():
        if not _is_date(day):
            raise ValueError(f"drinks.json fetched {brand}: must be a date YYYY-MM-DD, got {day!r}")

    if not isinstance(data["drinks"], list):
        raise ValueError("drinks.json drinks: not a list")
    drinks: dict[str, DrinkRecord] = {}
    for index, item in enumerate(data["drinks"]):
        record = _parse_record(item, f"drinks.json drinks[{index}]", fetched)
        if record.id in drinks:
            raise ValueError(f"drinks.json: duplicate id {record.id}")
        drinks[record.id] = record
    return DrinksFile(data["version"], fetched, drinks)


def _parse_record(item: object, where: str, fetched: dict[str, str]) -> DrinkRecord:
    if not isinstance(item, dict):
        raise ValueError(f"{where}: not an object")
    if isinstance(item.get("id"), str):
        where = f"{where} {item['id']}"

    missing = sorted(RECORD_CHECKS.keys() - item.keys())
    extra = sorted(item.keys() - RECORD_CHECKS.keys())
    if missing:
        raise ValueError(f"{where}: missing {', '.join(missing)}")
    if extra:
        raise ValueError(f"{where}: unknown {', '.join(extra)}")
    for field, (check, expected) in RECORD_CHECKS.items():
        if not check(item[field]):
            raise ValueError(f"{where}: {field} must be {expected}, got {item[field]!r}")

    record = DrinkRecord(**item)
    if record.id != drink_id(record):
        raise ValueError(f"{where}: id doesn't match drink_id {drink_id(record)}")
    if record.first_seen > record.last_seen:
        raise ValueError(f"{where}: first_seen {record.first_seen} is after last_seen {record.last_seen}")
    if record.brand not in fetched:
        raise ValueError(f"{where}: brand {record.brand} has no fetched date")
    return record


def dump_drinks_file(file: DrinksFile) -> str:
    """drinks.json text. Sorted, so the same data always gives the same bytes."""
    drinks = [
        {
            "id": record.id,
            **{f: getattr(record, f) for f in DRINK_FIELDS},
            "first_seen": record.first_seen,
            "last_seen": record.last_seen,
        }
        for _, record in sorted(file.drinks.items())
    ]
    data = {"version": file.version, "fetched": dict(sorted(file.fetched.items())), "drinks": drinks}
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def merge(old: DrinksFile | None, run: dict[str, Drink], fetched: dict[str, str]) -> DrinksFile:
    """Records after this run: seen drinks updated, new ones added, the rest kept.

    `run` is id -> Drink from prepare_run; `fetched` is this run's fetch date
    per brand. The version is carried over; the build script sets it.
    """
    old = old or _EMPTY
    for brand, day in fetched.items():
        if not _is_date(day):
            raise ValueError(f"fetch date for {brand}: must be a date YYYY-MM-DD, got {day!r}")
        if brand in old.fetched and day < old.fetched[brand]:
            raise ValueError(
                f"{brand}: fetch date {day} is earlier than drinks.json's "
                f"{old.fetched[brand]} (old raw files?)"
            )
    no_date = sorted({d.brand for d in run.values()} - fetched.keys())
    if no_date:
        raise ValueError(f"no fetch date for {', '.join(no_date)}")

    drinks = dict(old.drinks)
    for id_, drink in run.items():
        day = fetched[drink.brand]
        before = old.drinks.get(id_)
        drinks[id_] = DrinkRecord(
            **{f: getattr(drink, f) for f in DRINK_FIELDS},
            id=id_,
            first_seen=before.first_seen if before else day,
            last_seen=day,
        )
    return DrinksFile(old.version, {**old.fetched, **fetched}, drinks)


@dataclass(frozen=True)
class Change:
    id: str
    field: str
    old: object
    new: object


@dataclass(frozen=True)
class ChangedId:
    brand: str
    code: str
    old_id: str
    new_id: str


@dataclass(frozen=True)
class Diff:
    """Ids by what happened to them in this run, each list sorted by id."""

    added: list[str]
    gone: list[str]
    back: list[str]
    changed: list[Change]
    changed_ids: list[ChangedId]


def diff(old: DrinksFile | None, run: dict[str, Drink], fetched: dict[str, str]) -> Diff:
    """Compare the last file with this run, for the brands fetched in this run.

    A brand in `fetched` with no drinks in `run` counts as fetched, so all of
    its drinks show as gone.
    """
    old = old or _EMPTY
    added = sorted(run.keys() - old.drinks.keys())
    gone = sorted(
        id_
        for id_, record in old.drinks.items()
        if record.brand in fetched and id_ not in run and _on_sale(record, old)
    )
    back = sorted(
        id_ for id_, record in old.drinks.items() if id_ in run and not _on_sale(record, old)
    )

    changed = []
    for id_ in sorted(run.keys() & old.drinks.keys()):
        before, after = old.drinks[id_], run[id_]
        for field in DRINK_FIELDS:
            if getattr(before, field) != getattr(after, field):
                changed.append(Change(id_, field, getattr(before, field), getattr(after, field)))

    by_code: dict[tuple[str, str], list[DrinkRecord]] = {}
    for record in old.drinks.values():
        by_code.setdefault((record.brand, record.code), []).append(record)
    changed_ids = []
    for new_id in added:
        drink = run[new_id]
        for record in sorted(by_code.get((drink.brand, drink.code), []), key=lambda r: r.id):
            if record.id not in run:
                changed_ids.append(ChangedId(drink.brand, drink.code, record.id, new_id))
    return Diff(added, gone, back, changed, changed_ids)


def _exact(value: Number) -> Decimal:
    # Floats like 0.3 aren't exact, so 0.3 -> 0.45 would count as just over 50%.
    return Decimal(str(value))


def stop_reasons(old: DrinksFile | None, result: Diff) -> list[str]:
    """Why the build must stop unless the diff is accepted. Empty = no stop."""
    old = old or _EMPTY
    reasons = []

    on_sale: dict[str, int] = {}
    for record in old.drinks.values():
        if _on_sale(record, old):
            on_sale[record.brand] = on_sale.get(record.brand, 0) + 1
    gone: dict[str, int] = {}
    for id_ in result.gone:
        brand = old.drinks[id_].brand
        gone[brand] = gone.get(brand, 0) + 1
    for brand in sorted(gone):
        if gone[brand] * 10 > on_sale[brand]:
            reasons.append(
                f"{brand}: {gone[brand]} of {on_sale[brand]} on-sale drinks are gone (more than 10%)"
            )

    for change in result.changed:
        if change.field not in NUMBER_FIELDS or change.old is None or change.new is None:
            continue
        before, after = _exact(change.old), _exact(change.new)
        if abs(after - before) * 2 > abs(before):
            reasons.append(
                f"{change.id}: {change.field} {change.old} -> {change.new} (more than 50%)"
            )
    return reasons
