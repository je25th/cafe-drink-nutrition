"""Turn one run's parsed drinks into validated drinks keyed by id."""

import json
import math
from collections.abc import Callable
from dataclasses import dataclass, replace

from scraper.drink import Drink, drink_id

Overrides = dict[tuple[str, str], dict[str, object]]


def _is_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_number(value: object) -> bool:
    return (
        isinstance(value, int | float)
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _or_null(check: Callable[[object], bool]) -> Callable[[object], bool]:
    return lambda value: value is None or check(value)


# Every Drink field except the overrides key (brand, code).
OVERRIDE_CHECKS: dict[str, tuple[Callable[[object], bool], str]] = {
    "name": (_is_text, "a non-empty string"),
    "category": (_is_text, "a non-empty string"),
    "temp": (lambda v: v in ("hot", "iced", None), '"hot", "iced" or null'),
    "size_label": (_or_null(lambda v: isinstance(v, str)), "a string or null"),
    "size_ml": (
        _or_null(lambda v: isinstance(v, int) and not isinstance(v, bool)),
        "an integer or null",
    ),
    **{
        field: (_or_null(_is_number), "a number or null")
        for field in (
            "kcal",
            "sugar_g",
            "carbs_g",
            "protein_g",
            "fat_g",
            "sat_fat_g",
            "sodium_mg",
            "caffeine_mg",
        )
    },
    "source_url": (_is_text, "a non-empty string"),
}


def parse_overrides(text: str) -> Overrides:
    """Read overrides.json: brand -> product code -> fields to replace."""
    try:
        data = json.loads(text)
    except ValueError:
        raise ValueError("overrides.json: not JSON") from None
    if not isinstance(data, dict):
        raise ValueError("overrides.json: top level is not an object")

    overrides: Overrides = {}
    for brand, entries in data.items():
        if not isinstance(entries, dict):
            raise ValueError(f"overrides.json {brand}: not an object")
        for code, fields in entries.items():
            where = f"overrides.json {brand} {code}"
            if not isinstance(fields, dict):
                raise ValueError(f"{where}: not an object")
            if not fields:
                raise ValueError(f"{where}: empty entry")
            for field, value in fields.items():
                if field not in OVERRIDE_CHECKS:
                    raise ValueError(f"{where}: {field!r} can't be overridden")
                check, expected = OVERRIDE_CHECKS[field]
                if not check(value):
                    raise ValueError(f"{where}: {field} must be {expected}, got {value!r}")
            overrides[(brand, code)] = fields
    return overrides


def apply_overrides(
    drinks: list[Drink], overrides: Overrides
) -> tuple[list[Drink], list[tuple[str, str]]]:
    """Drinks with override fields replaced, and the override keys that matched nothing."""
    matched = set()
    result = []
    for drink in drinks:
        key = (drink.brand, drink.code)
        if key in overrides:
            matched.add(key)
            drink = replace(drink, **overrides[key])
        result.append(drink)
    return result, sorted(overrides.keys() - matched)


def _higher(a: Drink, b: Drink, field: str) -> Drink | None:
    va, vb = getattr(a, field), getattr(b, field)
    if va is None or vb is None or va == vb:
        return None
    return a if va > vb else b


def pair_temps(drinks: list[Drink]) -> tuple[list[Drink], list[Drink]]:
    """Set hot/iced for two same-name drinks with unknown temp: higher kcal is hot.

    Starbucks lists some hot and iced versions under one name. Sugar breaks a
    kcal tie; otherwise both stay None. Returns all drinks and the ones changed.
    """
    groups: dict[tuple[str, str], list[int]] = {}
    for index, drink in enumerate(drinks):
        groups.setdefault((drink.brand, "".join(drink.name.split())), []).append(index)

    result = list(drinks)
    changed = []
    for indexes in groups.values():
        if len(indexes) != 2:
            continue
        a, b = (drinks[i] for i in indexes)
        if a.temp is not None or b.temp is not None:
            continue
        hot = _higher(a, b, "kcal") or _higher(a, b, "sugar_g")
        if hot is None:
            continue
        for index, drink in zip(indexes, (a, b)):
            result[index] = replace(drink, temp="hot" if drink is hot else "iced")
            changed.append(index)
    return result, [result[i] for i in sorted(changed)]


def drop_no_kcal(drinks: list[Drink]) -> tuple[list[Drink], list[Drink]]:
    """Kept drinks and the ones left out because kcal is unknown. kcal 0 is kept."""
    kept = [d for d in drinks if d.kcal is not None]
    dropped = [d for d in drinks if d.kcal is None]
    return kept, dropped


def assign_ids(drinks: list[Drink]) -> dict[str, Drink]:
    """Drinks keyed by drink_id. ValueError lists every duplicate id with its codes."""
    by_id: dict[str, list[Drink]] = {}
    for drink in drinks:
        by_id.setdefault(drink_id(drink), []).append(drink)
    duplicates = [
        f"  {id_}: {', '.join(d.code for d in group)}"
        for id_, group in by_id.items()
        if len(group) > 1
    ]
    if duplicates:
        raise ValueError(
            "duplicate ids (tell them apart in overrides.json):\n" + "\n".join(duplicates)
        )
    return {id_: group[0] for id_, group in by_id.items()}


def validate(drinks: dict[str, Drink]) -> None:
    """ValueError listing every drink with kcal < 0."""
    problems = [
        f"  {d.brand} {d.code} {d.name}: kcal {d.kcal} < 0"
        for d in drinks.values()
        if d.kcal is not None and d.kcal < 0
    ]
    if problems:
        raise ValueError("invalid drinks:\n" + "\n".join(problems))


def sugar_warnings(drinks: dict[str, Drink]) -> list[tuple[Drink, str]]:
    """Drinks whose sugar doesn't fit their carbs or kcal, with the reason.

    Warnings for the report, never a stop: the values are kept as the brand
    published them, because guessing a fix would invent data.
    """
    warnings = []
    for d in drinks.values():
        if d.sugar_g is None:
            continue
        # Sugar is part of carbs; brands round, so allow 1g.
        if d.carbs_g is not None and d.sugar_g > d.carbs_g + 1:
            warnings.append((d, f"sugar_g {d.sugar_g} > carbs_g {d.carbs_g} + 1"))
        # Sugar has 4 kcal/g. The 5 kcal slack covers kcal shown in steps of 5.
        if d.kcal is not None and d.sugar_g * 4 > d.kcal + 5:
            warnings.append((d, f"sugar_g {d.sugar_g} x 4 > kcal {d.kcal} + 5"))
    return warnings


@dataclass(frozen=True)
class RunResult:
    drinks: dict[str, Drink]
    unmatched_overrides: list[tuple[str, str]]
    paired: list[Drink]
    dropped: list[Drink]
    sugar_warnings: list[tuple[Drink, str]]


def prepare_run(drinks: list[Drink], overrides: Overrides) -> RunResult:
    """overrides -> same-name pairs -> drop no kcal -> ids -> validate."""
    drinks, unmatched = apply_overrides(drinks, overrides)
    drinks, paired = pair_temps(drinks)
    drinks, dropped = drop_no_kcal(drinks)
    by_id = assign_ids(drinks)
    validate(by_id)
    return RunResult(by_id, unmatched, paired, dropped, sugar_warnings(by_id))
