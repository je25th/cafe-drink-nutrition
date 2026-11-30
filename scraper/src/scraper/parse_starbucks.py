"""Parse one saved Starbucks category file into Drinks."""

import json
from typing import Literal

from scraper.drink import Drink, to_number
from scraper.fetch_starbucks import CATEGORIES

SIZE_LABEL = "Tall"
SIZE_ML = 355
DRINK_PAGE_URL = "https://www.starbucks.co.kr/menu/drink_view.do?product_cd={code}"

# 콜드 브루, 프라푸치노, 블렌디드, 스타벅스 피지오, 스타벅스 리프레셔
ALWAYS_COLD = {"W0000171", "W0000004", "W0000005", "W0000061", "W0000422"}

NUMBER_FIELDS = {
    "kcal": "kcal",
    "sugars": "sugar_g",
    "chabo": "carbs_g",
    "protein": "protein_g",
    "fat": "fat_g",
    "sat_FAT": "sat_fat_g",
    "sodium": "sodium_mg",
    "caffeine": "caffeine_mg",
}
REQUIRED_FIELDS = ("product_CD", "product_NM", *NUMBER_FIELDS)


def starbucks_temp(name: str, category_code: str) -> Literal["hot", "iced"] | None:
    """Hot or iced from the drink name and category; None when unclear.

    Starbucks sells iced drinks as separate products with "아이스" in the name.
    """
    iced, hot = "아이스" in name, "핫" in name
    if iced and hot:
        return None
    if iced:
        return "iced"
    if hot:
        return "hot"
    # "제주 오션 파인애플 피지오" is listed under 기타 제조 음료, not the fizzio tab.
    if category_code in ALWAYS_COLD or "피지오" in name:
        return "iced"
    return None


def parse_starbucks(raw: bytes | str, category_code: str) -> list[Drink]:
    """Drinks from one category file, in raw order. ValueError on unexpected data."""
    where = f"starbucks {category_code}"
    if category_code not in CATEGORIES:
        raise ValueError(f"{where}: unknown category code")
    try:
        data = json.loads(raw)
    except ValueError:
        raise ValueError(f"{where}: not JSON") from None
    items = data.get("list") if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise ValueError(f'{where}: no "list" array')
    return [
        _parse_item(item, f"{where} item {index}", category_code)
        for index, item in enumerate(items)
    ]


def _parse_item(item: object, where: str, category_code: str) -> Drink:
    if not isinstance(item, dict):
        raise ValueError(f"{where}: not an object")
    code = item.get("product_CD")
    if isinstance(code, str) and code.strip():
        where = f"{where} ({code})"
    missing = [field for field in REQUIRED_FIELDS if field not in item]
    if missing:
        raise ValueError(f"{where}: missing {', '.join(missing)}")
    if not isinstance(code, str) or not code.strip():
        raise ValueError(f"{where}: empty product_CD")
    name = item["product_NM"].strip() if isinstance(item["product_NM"], str) else ""
    if not name:
        raise ValueError(f"{where}: empty name")

    numbers = {}
    for raw_field, field in NUMBER_FIELDS.items():
        value = item[raw_field]
        if value is not None and not isinstance(value, str):
            raise ValueError(f"{where} {raw_field}: not a string: {value!r}")
        try:
            numbers[field] = to_number(value)
        except ValueError as error:
            raise ValueError(f"{where} {raw_field}: {error}") from error

    return Drink(
        code=code,
        brand="starbucks",
        name=name,
        category=CATEGORIES[category_code],
        temp=starbucks_temp(name, category_code),
        size_label=SIZE_LABEL,
        size_ml=SIZE_ML,
        source_url=DRINK_PAGE_URL.format(code=code),
        **numbers,
    )
