"""Parse one saved Paik's (빽다방) menu page into Drinks."""

import re
from dataclasses import dataclass
from typing import Literal

from bs4 import BeautifulSoup, Tag

from scraper.drink import Drink, Number, to_number
from scraper.fetch_paik import CATEGORIES, MENU_URL

# [위험 높음] 빽다방 워드프레스 테마의 클래스 이름(menu_list, menu_tit,
# menu_ingredient_basis, ingredient_table)과 영양성분 항목 이름에 의존한다.
# 테마나 표기가 바뀌면 틀린 데이터를 쓰지 않고 ValueError로 멈추므로, 저장된
# 페이지를 열어 보고 아래 선택자나 LABELS를 직접 고쳐야 한다.

# 빽스치노 is blended with ice, like Starbucks' 프라푸치노.
ALWAYS_COLD = {"menu_ccino"}

NUMBER_FIELDS = (
    "kcal",
    "sugar_g",
    "carbs_g",
    "protein_g",
    "fat_g",
    "sat_fat_g",
    "sodium_mg",
    "caffeine_mg",
)
# Label (whitespace removed, unit split off) -> (field, or None to skip; unit).
LABELS: dict[str, tuple[str | None, str]] = {
    "칼로리": ("kcal", "kcal"),
    "열량": ("kcal", "kcal"),
    "당류": ("sugar_g", "g"),
    "탄수화물": ("carbs_g", "g"),
    "단백질": ("protein_g", "g"),
    "포화지방": ("sat_fat_g", "g"),
    "나트륨": ("sodium_mg", "mg"),
    "카페인": ("caffeine_mg", "mg"),
    "에리스리톨": (None, "g"),
}
# "Not detected": measured, and below what the test can find.
UNDETECTED = "불검출"

_LABEL = re.compile(r"(?P<label>[^()]+)(?:\((?P<unit>[^()]*)\))?")
# The site once wrote "510m", so the final "l" is optional.
_CUP_SIZE = re.compile(r"컵용량\s*:\s*(\d+)\s*ml?$")
_HOT = re.compile(r"(?<![A-Za-z])HOT(?![A-Za-z])")
_ICED = re.compile(r"(?<![A-Za-z])ICED(?![A-Za-z])")
_TEMP_MARKER = re.compile(r"\(\s*(?:HOT|ICED)\s*\)|(?<![A-Za-z])(?:HOT|ICED)(?![A-Za-z])")


@dataclass(frozen=True)
class PaikPage:
    """The drinks of one page, and the (code, field) values read from "불검출" as 0."""

    drinks: list[Drink]
    undetected: list[tuple[str, str]]


def paik_temp(name: str, slug: str) -> Literal["hot", "iced"] | None:
    """Hot or iced from the menu name as shown and the page; None when unclear."""
    hot = bool(_HOT.search(name)) or "핫" in name
    iced = bool(_ICED.search(name)) or "아이스" in name
    if hot and iced:
        return None
    if hot:
        return "hot"
    if iced:
        return "iced"
    return "iced" if slug in ALWAYS_COLD else None


def clean_name(name: str) -> str:
    """The menu name without its HOT / ICED marker, since temp holds it."""
    return " ".join(_TEMP_MARKER.sub(" ", name).split())


def parse_paik(html: bytes | str, slug: str) -> PaikPage:
    """Drinks from one menu page, in page order. ValueError on unexpected data."""
    where = f"paik {slug}"
    if slug not in CATEGORIES:
        raise ValueError(f"{where}: unknown menu page")
    text = html.decode("utf-8") if isinstance(html, bytes) else html
    menu_lists = BeautifulSoup(text, "html.parser").select("div.menu_list")
    if len(menu_lists) != 1:
        raise ValueError(
            f"{where}: expected one menu_list, found {len(menu_lists)} "
            "(the page layout may have changed)"
        )
    titles = menu_lists[0].select("p.menu_tit")
    if not titles:
        raise ValueError(f"{where}: 0 drinks (the page layout may have changed)")

    drinks: list[Drink] = []
    undetected: list[tuple[str, str]] = []
    for index, title in enumerate(titles):
        drink, fields = _parse_drink(title, f"{where} drink {index}", slug)
        drinks.append(drink)
        undetected += [(drink.code, field) for field in fields]
    return PaikPage(drinks, undetected)


def _parse_drink(title: Tag, where: str, slug: str) -> tuple[Drink, list[str]]:
    shown = title.get_text().strip()
    if not shown:
        raise ValueError(f"{where}: empty name")
    code = "".join(shown.split())
    where = f"{where} ({code})"
    name = clean_name(shown)
    if not name:
        raise ValueError(f"{where}: empty name without HOT/ICED")
    item = title.find_parent("li")
    if item is None:
        raise ValueError(f"{where}: name is not inside a list item")

    numbers, undetected = _nutrition(item, where)
    drink = Drink(
        code=code,
        brand="paik",
        name=name,
        category=CATEGORIES[slug],
        temp=paik_temp(shown, slug),
        size_label=None,
        size_ml=_cup_size(item),
        source_url=MENU_URL.format(slug=slug),
        **numbers,
    )
    return drink, undetected


def _nutrition(item: Tag, where: str) -> tuple[dict[str, Number | None], list[str]]:
    numbers: dict[str, Number | None] = dict.fromkeys(NUMBER_FIELDS)
    seen: set[str] = set()
    undetected: list[str] = []
    for row in item.select("ul.ingredient_table > li"):
        cells = row.find_all("div", recursive=False)
        if len(cells) != 2:
            raise ValueError(f"{where}: a nutrition row is not a label and a value")
        label_text = "".join(cells[0].get_text().split())
        match = _LABEL.fullmatch(label_text)
        if match is None or match["label"] not in LABELS:
            raise ValueError(f"{where}: unknown nutrition label {label_text!r}")
        field, unit = LABELS[match["label"]]
        if match["unit"] is not None and match["unit"] != unit:
            raise ValueError(f"{where}: {label_text!r} is not in {unit}")
        if field is None:
            continue
        if field in seen:
            raise ValueError(f"{where}: {field} appears twice")
        seen.add(field)

        value = cells[1].get_text().strip()
        if value == UNDETECTED:
            numbers[field] = 0
            undetected.append(field)
            continue
        try:
            numbers[field] = to_number(value)
        except ValueError as error:
            raise ValueError(f"{where} {label_text}: {error}") from error
    return numbers, undetected


def _cup_size(item: Tag) -> int | None:
    """The 컵용량 in ml; None when the line is missing or can't be read."""
    for line in item.select("p.menu_ingredient_basis"):
        text = line.get_text().strip()
        if "컵용량" in text:
            match = _CUP_SIZE.search(text)
            return int(match[1]) if match else None
    return None
