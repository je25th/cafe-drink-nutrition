"""Build web/public/drinks.json from the raw files, and print a report to review.

Run from `scraper/`: `.venv/bin/python -m scraper.build_drinks [--accept]`
"""

import argparse
import os
import sys
from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from pathlib import Path

from scraper.build import RunResult, parse_overrides, prepare_run
from scraper.drink import Drink, drink_id
from scraper.fetch_paik import CATEGORIES as PAIK_CATEGORIES
from scraper.fetch_starbucks import CATEGORIES
from scraper.merge import Diff, diff, dump_drinks_file, merge, parse_drinks_file, stop_reasons
from scraper.parse_paik import parse_paik
from scraper.parse_starbucks import parse_starbucks

SCRAPER_DIR = Path(__file__).resolve().parents[2]
RAW_DIR = SCRAPER_DIR / "raw"
# [주의] 스타벅스 사이즈는 자동으로 알 수 없다. 스타벅스 음료는 모두 Tall/355ml로
# 파싱되고, 트렌타·MINI·Bottle·병 주스처럼 다른 사이즈는 이 파일에 손으로 넣은 것만
# 고쳐진다. 새 비-Tall 음료가 나오면 overrides.json에 직접 추가해야 한다.
# 빽다방은 컵용량에서 읽고, 못 읽으면 리포트 "size unknown"에 나온다.
OVERRIDES_PATH = SCRAPER_DIR / "overrides.json"
OUT_PATH = SCRAPER_DIR.parent / "web" / "public" / "drinks.json"


def read_starbucks(raw_dir: Path) -> tuple[list[Drink], str]:
    """Every category file in raw_dir, parsed, and the fetch date."""
    fetched = (raw_dir / "fetched_at.txt").read_text(encoding="utf-8").strip()
    drinks: list[Drink] = []
    for code in CATEGORIES:
        drinks += parse_starbucks((raw_dir / f"{code}.json").read_bytes(), code)
    return drinks, fetched


def read_paik(raw_dir: Path) -> tuple[list[Drink], list[tuple[str, str]], str]:
    """Every menu page in raw_dir, parsed: drinks, (code, field) read from "불검출", fetch date."""
    fetched = (raw_dir / "fetched_at.txt").read_text(encoding="utf-8").strip()
    drinks: list[Drink] = []
    undetected: list[tuple[str, str]] = []
    for slug in PAIK_CATEGORIES:
        page = parse_paik((raw_dir / f"{slug}.html").read_bytes(), slug)
        drinks += page.drinks
        undetected += page.undetected
    return drinks, undetected, fetched


def _show(value: object) -> str:
    return "null" if value is None else str(value)


def _section(title: str, lines: list[str]) -> list[str]:
    return [f"{title}: {len(lines)}", *(f"  {line}" for line in lines or ["none"])]


def _with_code(drink: Drink) -> str:
    return f"{drink_id(drink)} ({drink.code})"


def format_report(
    run: RunResult,
    result: Diff,
    reasons: list[str],
    first_build: bool,
    undetected: Sequence[tuple[str, str, str]] = (),
) -> str:
    """The text to review before a build is written.

    `undetected` is (brand, code, field) for each value read from "불검출" as 0.
    """
    sections = [
        _section(
            "temp unknown",
            [_with_code(d) for _, d in sorted(run.drinks.items()) if d.temp is None],
        ),
        _section(
            "size unknown",
            [_with_code(d) for _, d in sorted(run.drinks.items()) if d.size_ml is None],
        ),
        _section(
            "undetected -> 0",
            [f"{brand} {code}: {field}" for brand, code, field in undetected],
        ),
        _section(
            "hot/iced from a same-name pair",
            [f"{_with_code(d)} kcal {_show(d.kcal)}" for d in sorted(run.paired, key=drink_id)],
        ),
        _section("left out without kcal", [_with_code(d) for d in sorted(run.dropped, key=drink_id)]),
        _section(
            "sugar warnings",
            [f"{_with_code(d)}: {reason}" for d, reason in run.sugar_warnings],
        ),
        _section(
            "overrides that matched nothing",
            [f"{brand} {code}" for brand, code in run.unmatched_overrides],
        ),
        _section(
            "changed ids",
            [f"{c.old_id} -> {c.new_id} ({c.code})" for c in result.changed_ids],
        ),
        [f"added: {len(result.added)} (first build)"]
        if first_build
        else _section("added", result.added),
        _section("no longer on sale", result.gone),
        _section("back on sale", result.back),
        _section(
            "changed values",
            [f"{c.id}: {c.field} {_show(c.old)} -> {_show(c.new)}" for c in result.changed],
        ),
        _section("stop reasons", reasons),
    ]
    return "\n".join(line for section in sections for line in section)


def _write(path: Path, text: str) -> None:
    """Write via a temp file, so drinks.json is never half-written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(text, encoding="utf-8")
    os.replace(temp, path)


def run(raw_dir: Path, overrides_path: Path, out_path: Path, today: str, accept: bool) -> int:
    """Build drinks.json and print the report. Returns the exit code."""
    try:
        overrides = parse_overrides(overrides_path.read_text(encoding="utf-8"))
        starbucks, starbucks_fetched = read_starbucks(raw_dir / "starbucks")
        paik, paik_undetected, paik_fetched = read_paik(raw_dir / "paik")
        drinks = starbucks + paik
        fetched = {"starbucks": starbucks_fetched, "paik": paik_fetched}
        undetected = [("paik", code, field) for code, field in paik_undetected]
        old = parse_drinks_file(out_path.read_text(encoding="utf-8")) if out_path.exists() else None
        result = prepare_run(drinks, overrides)
        merged = merge(old, result.drinks, fetched)
        changes = diff(old, result.drinks, fetched)
    except (OSError, ValueError) as error:
        print(f"Build failed, nothing written: {error}", file=sys.stderr)
        return 1

    reasons = stop_reasons(old, changes)
    print(format_report(result, changes, reasons, first_build=old is None, undetected=undetected))
    if reasons and not accept:
        print("Not written. Review the diff, then run again with --accept.")
        return 1
    _write(out_path, dump_drinks_file(replace(merged, version=today)))
    print(f"Wrote {out_path} ({len(merged.drinks)} drinks)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Build web/public/drinks.json from scraper/raw/.")
    parser.add_argument(
        "--accept",
        action="store_true",
        help="write even though the diff stopped the build (after reviewing it)",
    )
    args = parser.parse_args()
    return run(RAW_DIR, OVERRIDES_PATH, OUT_PATH, date.today().isoformat(), args.accept)


if __name__ == "__main__":
    sys.exit(main())
