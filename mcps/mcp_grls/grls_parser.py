"""Разбор таблицы результатов поиска ГРЛС."""

from __future__ import annotations

import re

from bs4 import BeautifulSoup

# Идентификаторы элементов в HTML ГРЛС
TABLE_ID = "ctl00_plate_gr"
TOTAL_ID = "ctl00_plate_lrecn"

# Идентификатор записи лежит в onclick строки: det('guid', 0)
GUID_PATTERN = re.compile(r"det\('([0-9a-fA-F-]{36})'")

# Позиции колонок в строке таблицы результатов
COL_NAME = 1
COL_MNN = 2
COL_FORM = 3
COL_HOLDER = 4
COL_COUNTRY = 5
COL_REG = 6
COL_STATE = 10
MIN_CELLS = COL_STATE + 1


def _cells(row) -> list[str]:
    """Возвращает тексты ячеек строки таблицы без лишних пробелов."""
    return [cell.get_text(" ", strip=True) for cell in row.find_all("td")]


def _guid(row) -> str:
    """Достаёт routingGuid из обработчика onclick строки таблицы."""
    found = GUID_PATTERN.search(row.get("onclick") or "")
    return found.group(1) if found else ""


def variants(html: str) -> list[dict[str, str]]:
    """Возвращает найденные препараты из таблицы результатов ГРЛС.

    Каждый вариант содержит торговое наименование, МНН, форму выпуска,
    держателя регистрационного удостоверения, страну, номер РУ, состояние
    и routingGuid для перехода в карточку препарата.

    Args:
        html: HTML страницы с результатами поиска.

    Returns:
        Список словарей в порядке выдачи; пустой список, если таблицы нет.
    """
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table", attrs={"id": TABLE_ID})
    if table is None:
        return []

    found: list[dict[str, str]] = []
    for row in table.find_all("tr"):
        cells = _cells(row)
        if len(cells) < MIN_CELLS:
            continue
        found.append(
            {
                "name": cells[COL_NAME],
                "mnn": cells[COL_MNN],
                "form": cells[COL_FORM],
                "holder": cells[COL_HOLDER],
                "country": cells[COL_COUNTRY],
                "reg": cells[COL_REG],
                "state": cells[COL_STATE],
                "guid": _guid(row),
            }
        )
    return found


def found_total(html: str) -> int:
    """Возвращает число найденных записей из подписи "Найдено: N".

    Args:
        html: HTML страницы с результатами поиска.

    Returns:
        Число записей или 0, если подпись не найдена.
    """
    soup = BeautifulSoup(html, "html.parser")
    label = soup.find(id=TOTAL_ID)
    if label is None:
        return 0
    digits = "".join(char for char in label.get_text() if char.isdigit())
    return int(digits) if digits else 0
