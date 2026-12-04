"""Запись результата в Excel: «зебра» из строк препаратов и строк со ссылками."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font

# Оформление результата
HEADER_FONT = Font(bold=True)
LINK_FONT = Font(color="0563C1", underline="single")
COLUMN_WIDTH = 45


def _text(value: object) -> str:
    """Приводит значение ячейки к строке, пустые значения — в пустую строку."""
    return "" if pd.isna(value) else str(value)


def write_result(
    dataframe: pd.DataFrame,
    links: dict[int, list[str]],
    output_path: Path,
    links_limit: int = 10,
) -> Path:
    """Сохраняет таблицу в формате «зебры»: строка препарата, под ней строка ссылок.

    В строке ссылок каждая ссылка лежит в своей ячейке и является гиперссылкой,
    поэтому по ней можно кликнуть и открыть страницу в браузере.
    """
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Результат"
    titles = [str(column) for column in dataframe.columns]
    for position, title in enumerate(titles, start=1):
        sheet.cell(row=1, column=position, value=title).font = HEADER_FONT
    first_link_column = len(titles) + 1
    for offset in range(links_limit):
        cell = sheet.cell(row=1, column=first_link_column + offset, value=f"Ссылка {offset + 1}")
        cell.font = HEADER_FONT
    row = 2
    for index, values in dataframe.iterrows():
        for position, value in enumerate(values.tolist(), start=1):
            sheet.cell(row=row, column=position, value=_text(value))
        row += 1
        row_links = links.get(index, [])
        for offset, url in enumerate(row_links[:links_limit]):
            cell = sheet.cell(row=row, column=first_link_column + offset, value=url)
            cell.hyperlink = url
            cell.font = LINK_FONT
        if row_links:
            row += 1
    for position in range(1, first_link_column + links_limit):
        letter = sheet.cell(row=1, column=position).column_letter
        sheet.column_dimensions[letter].width = COLUMN_WIDTH
    workbook.save(output_path)
    return output_path
