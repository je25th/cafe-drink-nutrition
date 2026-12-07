import json
import shutil
from pathlib import Path

import pytest

from scraper import Drink, drink_id
from scraper.build import RunResult
from scraper.build_drinks import format_report, read_paik, read_starbucks, run
from scraper.fetch_starbucks import CATEGORIES
from scraper.merge import Change, ChangedId, Diff, parse_drinks_file

COLD_BREW_FILE = Path(__file__).parent / "fixtures" / "starbucks" / "W0000171.json"
PAIK_FIXTURES = Path(__file__).parent / "fixtures" / "paik"
TODAY = "2026-12-02"
TRENTA_OVERRIDE = {"starbucks": {"9200000004770": {"name": "콜드 브루 트렌타"}}}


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


def empty_diff(**changes):
    values = dict(added=[], gone=[], back=[], changed=[], changed_ids=[])
    values.update(changes)
    return Diff(**values)


def empty_run(**changes):
    values = dict(drinks={}, unmatched_overrides=[], paired=[], dropped=[], sugar_warnings=[])
    values.update(changes)
    return RunResult(**values)


# format_report


def test_format_report_empty_sections_say_none():
    text = format_report(empty_run(), empty_diff(), [], first_build=False)
    assert text.splitlines()[:6] == [
        "temp unknown: 0",
        "  none",
        "size unknown: 0",
        "  none",
        "undetected -> 0: 0",
        "  none",
    ]
    assert text.count("  none") == 13


def test_format_report_entries():
    unknown = make_drink(name="블랙 티", code="11", temp=None, size_ml=None)
    hot = make_drink(name="아인슈페너", code="12", kcal=470)
    no_kcal = make_drink(name="에스프레소 플라이트", code="13", kcal=None)
    sweet = make_drink(name="피지오", code="14", sugar_g=16, carbs_g=0)
    result = empty_run(
        drinks={drink_id(unknown): unknown, drink_id(hot): hot},
        unmatched_overrides=[("starbucks", "999")],
        paired=[hot],
        dropped=[no_kcal],
        sugar_warnings=[(sweet, "sugar_g 16 > carbs_g 0 + 1")],
    )
    changes = empty_diff(
        added=["starbucks-새음료-hot"],
        gone=["starbucks-겨울음료-hot"],
        back=["starbucks-여름음료-iced"],
        changed=[Change("starbucks-라떼-hot", "sugar_g", None, 10)],
        changed_ids=[ChangedId("starbucks", "7", "starbucks-아인슈페너", "starbucks-아인슈페너-hot")],
    )
    undetected = [("paik", "제로슈거매실티HOT", "sugar_g")]
    lines = format_report(result, changes, [], first_build=False, undetected=undetected).splitlines()
    assert lines == [
        "temp unknown: 1",
        "  starbucks-블랙티 (11)",
        "size unknown: 1",
        "  starbucks-블랙티 (11)",
        "undetected -> 0: 1",
        "  paik 제로슈거매실티HOT: sugar_g",
        "hot/iced from a same-name pair: 1",
        "  starbucks-아인슈페너-hot (12) kcal 470",
        "left out without kcal: 1",
        "  starbucks-에스프레소플라이트-hot (13)",
        "sugar warnings: 1",
        "  starbucks-피지오-hot (14): sugar_g 16 > carbs_g 0 + 1",
        "overrides that matched nothing: 1",
        "  starbucks 999",
        "changed ids: 1",
        "  starbucks-아인슈페너 -> starbucks-아인슈페너-hot (7)",
        "added: 1",
        "  starbucks-새음료-hot",
        "no longer on sale: 1",
        "  starbucks-겨울음료-hot",
        "back on sale: 1",
        "  starbucks-여름음료-iced",
        "changed values: 1",
        "  starbucks-라떼-hot: sugar_g null -> 10",
        "stop reasons: 0",
        "  none",
    ]


def test_format_report_first_build_shows_only_the_added_count():
    changes = empty_diff(added=["a", "b", "c"])
    text = format_report(empty_run(), changes, [], first_build=True)
    assert "added: 3 (first build)" in text.splitlines()
    assert "  a" not in text


def test_format_report_stop_reasons():
    reasons = ["starbucks: 3 of 19 on-sale drinks are gone (more than 10%)"]
    text = format_report(empty_run(), empty_diff(), reasons, first_build=False)
    assert text.endswith("stop reasons: 1\n  " + reasons[0])


# read_starbucks and run


@pytest.fixture
def paths(tmp_path):
    raw = tmp_path / "raw"
    starbucks = raw / "starbucks"
    starbucks.mkdir(parents=True)
    for code in CATEGORIES:
        (starbucks / f"{code}.json").write_text('{"list": []}', encoding="utf-8")
    shutil.copy(COLD_BREW_FILE, starbucks / "W0000171.json")
    (starbucks / "fetched_at.txt").write_text("2026-11-27\n", encoding="utf-8")
    shutil.copytree(PAIK_FIXTURES, raw / "paik")
    (raw / "paik" / "fetched_at.txt").write_text("2026-12-03\n", encoding="utf-8")
    overrides = tmp_path / "overrides.json"
    overrides.write_text(json.dumps(TRENTA_OVERRIDE, ensure_ascii=False), encoding="utf-8")
    out = tmp_path / "web" / "public" / "drinks.json"
    return raw, overrides, out


def build(paths, today=TODAY, accept=False):
    raw, overrides, out = paths
    return run(raw, overrides, out, today, accept)


def test_read_starbucks(paths):
    drinks, fetched = read_starbucks(paths[0] / "starbucks")
    assert fetched == "2026-11-27"
    assert len(drinks) == 22


def test_read_paik(paths):
    drinks, undetected, fetched = read_paik(paths[0] / "paik")
    assert fetched == "2026-12-03"
    assert [d.category for d in drinks] == ["커피"] * 5 + ["빽스치노"] + ["음료"] * 2
    assert undetected == [
        ("디카페인더블에스프레소", "sugar_g"),
        ("아이스티샷추가(아샷추)", "sugar_g"),
        ("아이스티샷추가(아샷추)", "caffeine_mg"),
    ]


def test_run_first_build_writes_the_file(paths, capsys):
    assert build(paths) == 0
    file = parse_drinks_file(paths[2].read_text(encoding="utf-8"))
    assert file.version == TODAY
    assert file.fetched == {"paik": "2026-12-03", "starbucks": "2026-11-27"}
    assert len(file.drinks) == 29
    assert "starbucks-콜드브루트렌타-iced" in file.drinks
    assert "paik-시그니처딥크림라떼-hot" in file.drinks
    assert "paik-콜드브루오리지널커피원액" not in file.drinks
    output = capsys.readouterr().out
    assert "added: 29 (first build)" in output
    assert "  paik 아이스티샷추가(아샷추): caffeine_mg" in output
    assert "  paik-포도주스 (포도주스)" in output
    assert f"Wrote {paths[2]} (29 drinks)" in output
    assert not paths[2].with_name("drinks.json.tmp").exists()


def test_run_twice_changes_nothing(paths):
    assert build(paths) == 0
    first = paths[2].read_bytes()
    assert build(paths) == 0
    assert paths[2].read_bytes() == first


def test_run_stopped_diff_writes_nothing_unless_accepted(paths, capsys):
    raw, _, out = paths
    assert build(paths) == 0
    before = out.read_bytes()
    (raw / "starbucks" / "W0000171.json").write_text('{"list": []}', encoding="utf-8")
    (raw / "starbucks" / "fetched_at.txt").write_text("2026-12-01\n", encoding="utf-8")
    capsys.readouterr()

    assert build(paths) == 1
    assert out.read_bytes() == before
    output = capsys.readouterr().out
    assert "starbucks: 22 of 22 on-sale drinks are gone (more than 10%)" in output
    assert "Not written. Review the diff, then run again with --accept." in output

    assert build(paths, accept=True) == 0
    file = parse_drinks_file(out.read_text(encoding="utf-8"))
    assert file.fetched == {"paik": "2026-12-03", "starbucks": "2026-12-01"}
    assert len(file.drinks) == 29


def fails(paths, capsys, message):
    assert build(paths) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("Build failed, nothing written: ")
    assert message in captured.err


def test_run_duplicate_ids(paths, capsys):
    paths[1].write_text("{}", encoding="utf-8")
    fails(paths, capsys, "9200000004770, 9200000000038")
    assert not paths[2].exists()


def test_run_bad_override(paths, capsys):
    paths[1].write_text('{"starbucks": {"1": {"size": 500}}}', encoding="utf-8")
    fails(paths, capsys, "overrides.json starbucks 1: 'size' can't be overridden")
    assert not paths[2].exists()


def test_run_broken_old_file(paths, capsys):
    paths[2].parent.mkdir(parents=True)
    paths[2].write_text("{", encoding="utf-8")
    fails(paths, capsys, "drinks.json: not JSON")
    assert paths[2].read_text(encoding="utf-8") == "{"


@pytest.mark.parametrize(
    "path",
    [
        "starbucks/W0000060.json",
        "starbucks/fetched_at.txt",
        "paik/menu_drink.html",
        "paik/fetched_at.txt",
    ],
)
def test_run_missing_raw_file(paths, capsys, path):
    (paths[0] / path).unlink()
    fails(paths, capsys, path)
    assert not paths[2].exists()


def test_run_broken_paik_page(paths, capsys):
    (paths[0] / "paik" / "menu_ccino.html").write_text("<html></html>", encoding="utf-8")
    fails(paths, capsys, "paik menu_ccino: expected one menu_list, found 0")
    assert not paths[2].exists()
    assert not paths[2].exists()


def test_run_missing_overrides_file(paths, capsys):
    paths[1].unlink()
    fails(paths, capsys, "overrides.json")
