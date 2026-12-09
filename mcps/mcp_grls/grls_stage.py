"""Адаптер Excel: пакетный прогон таблицы через ядро ГРЛС.

Здесь только чтение строк, паузы между запросами, запись колонок и
кликабельных ссылок. Вся работа с сайтом ГРЛС живёт в grls_one.py — тот же
код использует MCP-инструмент get_instruction.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from app_log import say
from excel_handler import is_bad, name_column, read_table
from excel_links import add_hyperlinks
from grls_client import STATUS_RESULTS
from grls_one import process_drug
from grls_pause import pause_before_next
from paths import result_path
from settings import (
    CARD_COLUMN,
    GRLS_COLUMN,
    INSTR_COLUMN,
    LLM_COLUMN,
    MAKER_COLUMN,
)

# Пустая тройка значений для строк без результата
EMPTY_ROW = ("", "", "")


def query_name(dataframe: pd.DataFrame, index: int, column: str) -> str:
    """Возвращает название для поиска: из столбца LLM, иначе исходное.

    Args:
        dataframe: Таблица из Excel.
        index: Индекс строки.
        column: Имя колонки с исходным названием препарата.

    Returns:
        Название для поиска в ГРЛС (может быть пустым).
    """
    if LLM_COLUMN in dataframe.columns:
        value = dataframe.at[index, LLM_COLUMN]
        text = "" if pd.isna(value) else str(value).strip()
        if text and not text.startswith("ОШИБКА"):
            return text
    raw = dataframe.at[index, column]
    return "" if pd.isna(raw) else str(raw).strip()


def maker_name(dataframe: pd.DataFrame, index: int) -> str:
    """Возвращает производителя из строки чека (если колонка есть)."""
    if MAKER_COLUMN not in dataframe.columns:
        return ""
    value = dataframe.at[index, MAKER_COLUMN]
    return "" if pd.isna(value) else str(value).strip()


def variants_text(result: dict[str, Any]) -> str:
    """Готовит текст для колонки "торговые наименования грлс".

    Args:
        result: Результат обработки одного препарата из grls_one.

    Returns:
        JSON со всеми найденными вариантами, статус поиска либо пустая строка.
    """
    if result["variants"]:
        return json.dumps(result["variants"], ensure_ascii=False)
    return "" if result["status"] == STATUS_RESULTS else result["status"]


def _process_row(dataframe: pd.DataFrame, index: int, column: str) -> tuple[str, str, str]:
    """Обрабатывает одну строку таблицы через общее ядро ГРЛС.

    Args:
        dataframe: Таблица из Excel.
        index: Индекс строки.
        column: Имя колонки с исходным названием препарата.

    Returns:
        Тройку (варианты для Excel, ссылка на карточку, путь к инструкции).
    """
    query = query_name(dataframe, index, column)
    if not query:
        return EMPTY_ROW

    result = process_drug(query, maker_name(dataframe, index))
    say(f"[грлс] {index + 1}: {query} -> {result['status']}, вариантов {len(result['variants'])}")
    return (variants_text(result), result["card_url"], result["instruction"])


def fill_trade_names(file_path: Path, limit: int = 0) -> Path:
    """Проходит по строкам Excel и собирает данные из ГРЛС.

    Для каждой не-БАД строки выполняется поиск, найденные варианты пишутся
    в столбец "торговые наименования грлс" в виде JSON. Затем LLM выбирает
    подходящий вариант, открывается его карточка и скачивается инструкция.
    В готовом файле ссылки на карточку и инструкцию становятся кликабельными.

    Args:
        file_path: Путь к Excel-файлу (исходник или файл из results/).
        limit: Сколько поисков выполнить (0 — обработать все строки).

    Returns:
        Путь к сохранённому файлу результата в папке results/.
    """
    dataframe = read_table(file_path)
    column = name_column(dataframe)
    total = len(dataframe)
    say(f"[грлс] файл: {file_path.name}, строк: {total}, колонка: {column}")

    rows: list[tuple[str, str, str]] = []
    searched = 0
    for index, _ in dataframe[column].items():
        if limit and searched >= limit:
            say(f"[грлс] ограничение: выполнено поисков {searched}")
            break
        if is_bad(dataframe, index) or not query_name(dataframe, index, column):
            rows.append(EMPTY_ROW)
            continue
        if searched:
            pause_before_next(searched)
        rows.append(_process_row(dataframe, index, column))
        searched += 1

    rows.extend([EMPTY_ROW] * (total - len(rows)))
    dataframe[GRLS_COLUMN] = [row[0] for row in rows]
    dataframe[CARD_COLUMN] = [row[1] for row in rows]
    dataframe[INSTR_COLUMN] = [row[2] for row in rows]

    output = result_path(file_path)
    dataframe.to_excel(output, index=False)
    add_hyperlinks(output)
    say(f"[грлс] результат сохранён: {output}")
    return output
