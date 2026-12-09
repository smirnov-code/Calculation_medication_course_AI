"""Кликабельные ссылки в итоговом Excel: карточка ГРЛС и инструкция."""

from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Font
from openpyxl.worksheet.worksheet import Worksheet

from app_log import say
from settings import CARD_COLUMN, INSTR_COLUMN, RESULTS_DIR

# Оформление ссылки: синий текст с подчёркиванием, как в Excel по умолчанию
LINK_FONT = Font(color="0563C1", underline="single")

# Папка проекта: от неё считаются пути к скачанным инструкциям
PROJECT_DIR = RESULTS_DIR.parent


def column_index(sheet: Worksheet, title: str) -> int | None:
    """Возвращает номер колонки по её заголовку в первой строке.

    Args:
        sheet: Лист Excel.
        title: Заголовок искомого столбца.

    Returns:
        Номер колонки или None, если столбец не найден.
    """
    for cell in sheet[1]:
        if cell.value == title:
            return cell.column
    return None


def card_link(value: str) -> str:
    """Проверяет, что значение является адресом карточки ГРЛС."""
    return value if value.startswith("http") else ""


def pdf_link(value: str) -> str:
    """Превращает относительный путь к PDF в полный путь к файлу.

    В гиперссылку пишется обычный путь Windows (C:\\...\\файл.pdf), а не адрес
    file:///: Excel не открывает файловые адреса с закодированной кириллицей
    (%D0%A0%D0%B5...) и сообщает "Не удаётся открыть указанный файл".

    Args:
        value: Путь вида results\\instructions\\файл.pdf из ячейки Excel.

    Returns:
        Полный путь к существующему файлу или пустая строка, если файла нет.
    """
    if not value:
        return ""
    path = (PROJECT_DIR / value).resolve()
    return str(path) if path.exists() else ""


def apply_links(sheet: Worksheet, title: str, builder) -> int:
    """Проставляет гиперссылки в колонку и возвращает число ссылок.

    Args:
        sheet: Лист Excel.
        title: Заголовок столбца со ссылками.
        builder: Функция, превращающая текст ячейки в ссылку (или "").

    Returns:
        Сколько ячеек получило гиперссылку.
    """
    column = column_index(sheet, title)
    if column is None:
        return 0
    count = 0
    for row in range(2, sheet.max_row + 1):
        cell = sheet.cell(row=row, column=column)
        link = builder(str(cell.value or "").strip())
        if not link:
            continue
        cell.hyperlink = link
        cell.font = LINK_FONT
        count += 1
    return count


def add_hyperlinks(path: Path) -> None:
    """Делает кликабельными ссылки на карточку и на скачанную инструкцию.

    Файл открывается повторно после записи через pandas: только так можно
    поставить настоящие гиперссылки, которых to_excel не умеет.

    Args:
        path: Путь к готовому Excel-файлу результата.
    """
    workbook = load_workbook(path)
    sheet = workbook.active
    cards = apply_links(sheet, CARD_COLUMN, card_link)
    pdfs = apply_links(sheet, INSTR_COLUMN, pdf_link)
    workbook.save(path)
    say(f"[excel] гиперссылки: карточек {cards}, инструкций {pdfs}")
