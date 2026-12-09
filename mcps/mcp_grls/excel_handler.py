"""Чтение Excel, пропуск БАД и заполнение столбца "название от llm"."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from app_log import say
from llm_tasks import extract_name
from paths import result_path
from settings import BAD_MARK, LLM_COLUMN, MARKER_COLUMN, NAME_COLUMNS


def read_table(file_path: Path) -> pd.DataFrame:
    """Читает Excel и проверяет наличие колонки с названием препарата."""
    dataframe = pd.read_excel(file_path, dtype=str)
    if not any(column in dataframe.columns for column in NAME_COLUMNS):
        columns = ", ".join(map(str, dataframe.columns))
        raise ValueError(
            f"В файле '{file_path.name}' нет колонки с названием препарата "
            f"({', '.join(NAME_COLUMNS)}). Найденные колонки: {columns}"
        )
    return dataframe


def name_column(dataframe: pd.DataFrame) -> str:
    """Возвращает фактическое имя колонки с названием препарата."""
    for column in NAME_COLUMNS:
        if column in dataframe.columns:
            return column
    raise ValueError(f"Не найдена колонка с названием препарата: {NAME_COLUMNS}")


def is_bad(dataframe: pd.DataFrame, index: int) -> bool:
    """Проверяет, помечена ли строка как БАД в колонке отс/рх/бад."""
    if MARKER_COLUMN not in dataframe.columns:
        return False
    value = dataframe.at[index, MARKER_COLUMN]
    return not pd.isna(value) and BAD_MARK in str(value).strip().lower()


def has_llm_names(file_path: Path) -> bool:
    """Проверяет, есть ли в файле заполненный столбец "название от llm".

    Args:
        file_path: Путь к Excel-файлу.

    Returns:
        True, если столбец существует и содержит хотя бы одно значение.
    """
    dataframe = pd.read_excel(file_path, dtype=str)
    if LLM_COLUMN not in dataframe.columns:
        return False
    values = dataframe[LLM_COLUMN].fillna("").astype(str).str.strip()
    return bool(values.ne("").any())


def fill_llm_names(file_path: Path, limit: int = 0) -> Path:
    """Пишет в новый столбец название от LLM для всех строк, кроме БАД.

    Args:
        file_path: Путь к исходному Excel-файлу.
        limit: Сколько первых строк обработать (0 — обработать весь файл).

    Returns:
        Путь к сохранённому файлу результата в папке results/.
    """
    dataframe = read_table(file_path)
    column = name_column(dataframe)
    total = len(dataframe)
    say(f"[llm] файл: {file_path.name}, строк: {total}, колонка: {column}")

    values: list[str] = []
    for position, (index, value) in enumerate(dataframe[column].items()):
        if limit and position >= limit:
            say(f"[llm] ограничение: обработано {limit} строк из {total}")
            break
        raw = "" if pd.isna(value) else str(value).strip()
        if not raw or is_bad(dataframe, index):
            reason = "пусто" if not raw else f"БАД, пропуск — {raw}"
            say(f"[llm] {index + 1}/{total}: {reason}")
            values.append("")
            continue
        say(f"[llm] {index + 1}/{total}: {raw}")
        try:
            name = extract_name(raw)
        except Exception as error:  # сбой строки не должен ломать весь прогон
            name = f"ОШИБКА: {error}"
        say(f"[llm]       -> {name}")
        values.append(name)

    values.extend([""] * (total - len(values)))
    dataframe[LLM_COLUMN] = values
    output = result_path(file_path)
    dataframe.to_excel(output, index=False)
    say(f"[llm] результат сохранён: {output}")
    return output
