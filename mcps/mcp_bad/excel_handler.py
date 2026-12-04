"""Чтение входного Excel, сбор сайтов с инструкциями и сохранение результата."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

from search_agent import find_sites
from xlsx_writer import write_result

# Базовые пути, названия колонок и лимиты
BASE_DIR = Path(__file__).resolve().parent
RESULTS_DIR = BASE_DIR / "results"
NAME_COLUMNS = ("Название", "Номенклатура")
MARKER_COLUMN = "отс/рх/бад"
BAD_MARK = "бад"
SITES_LIMIT = 10


def read_drugs(file_path: Path) -> pd.DataFrame:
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


def _result_path(stem: str) -> Path:
    """Формирует путь к новому файлу результата с меткой даты и времени."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    return RESULTS_DIR / f"{stem}_result_{stamp}.xlsx"


def process_excel(file_path: Path) -> Path:
    """Обрабатывает Excel: под каждой строкой БАД пишет строку со ссылками."""
    dataframe = read_drugs(file_path)
    column = name_column(dataframe)
    total = len(dataframe)
    print(f"[excel] файл: {file_path.name}, строк: {total}, колонка: {column}")
    links: dict[int, list[str]] = {}
    for index, value in dataframe[column].items():
        drug_name = "" if pd.isna(value) else str(value).strip()
        if not is_bad(dataframe, index):
            continue
        print(f"[excel] строка {index + 1}/{total}: {drug_name or '— без названия —'}")
        if not drug_name:
            continue
        sites = find_sites(drug_name, SITES_LIMIT)
        links[index] = sites
        print(f"[excel] найдено сайтов: {len(sites)}")
    output_path = _result_path(file_path.stem)
    write_result(dataframe, links, output_path, SITES_LIMIT)
    print(f"[excel] результат сохранён: {output_path}")
    return output_path

