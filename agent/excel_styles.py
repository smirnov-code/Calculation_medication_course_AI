"""Оформление итогового Excel-файла: жирная шапка, ширина колонок, закреплённая строка и ссылки."""

from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from openpyxl.workbook.workbook import Workbook
from openpyxl.worksheet.worksheet import Worksheet

from agent_log import get_logger

logger = get_logger("agent.excel_styles")

# Предельная ширина колонки и запас под отступы внутри ячейки
MAX_COLUMN_WIDTH = 60
WIDTH_PADDING = 2

# Цвет и подчёркивание для кликабельных ссылок на файлы инструкций
LINK_COLOR = "0563C1"


def _text_length(value: object) -> int:
    """Возвращает длину текста в ячейке, для пустого значения — ноль."""
    return 0 if value is None else len(str(value))


def _apply_column_widths(sheet: Worksheet) -> None:
    """Подбирает ширину каждой колонки по самому длинному значению, но не более 60 символов."""
    for index, column in enumerate(sheet.iter_cols(), start=1):
        max_length = max((_text_length(cell.value) for cell in column), default=0)
        if max_length:
            letter = get_column_letter(index)
            sheet.column_dimensions[letter].width = min(max_length + WIDTH_PADDING, MAX_COLUMN_WIDTH)


def _open_active_sheet(file_path: Path) -> tuple[Workbook, Worksheet]:
    """Открывает книгу и возвращает её активный лист, если это обычный лист.

    Args:
        file_path: Путь к оформляемому файлу.

    Returns:
        Пара (книга, активный лист).

    Raises:
        ValueError: Если активного листа в книге нет.
    """
    workbook = load_workbook(file_path)
    # pandas пишет данные на первый (активный) лист, шапка всегда в первой строке
    sheet = workbook.active
    if sheet is None:
        raise ValueError(f"В файле {file_path.name} нет активного листа")
    return workbook, sheet


def style_result_file(file_path: Path) -> None:
    """Делает заголовки жирными по центру, подбирает ширину колонок и закрепляет верхнюю строку.

    Args:
        file_path: Путь к итоговому Excel-файлу.
    """
    workbook, sheet = _open_active_sheet(file_path)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal="center", vertical="center")
    _apply_column_widths(sheet)
    sheet.freeze_panes = "A2"
    workbook.save(file_path)


def apply_instruction_links(file_path: Path, links: dict[int, str], column_name: str) -> None:
    """Ставит в ячейки колонки инструкций кликабельные ссылки на скачанные PDF.

    Args:
        file_path: Путь к итоговому Excel-файлу.
        links: Соответствие "номер строки листа (с учётом шапки)" -> "путь к PDF".
        column_name: Название колонки, в которую ставятся ссылки.
    """
    if not links:
        return
    workbook, sheet = _open_active_sheet(file_path)

    column_index: int | None = None
    for cell in sheet[1]:
        if str(cell.value or "").strip() == column_name:
            column_index = cell.column
            break
    if column_index is None:
        logger.error("Колонка «%s» не найдена, ссылки не добавлены", column_name)
        return

    added = 0
    for row_number, target in sorted(links.items()):
        path = Path(target)
        if not path.exists():
            logger.warning("Строка %d: файл инструкции не найден: %s", row_number, path)
            continue
        cell = sheet.cell(row=row_number, column=column_index)
        # Обычный путь Windows (C:\...\файл.pdf): Excel не открывает file:/// с
        # закодированной кириллицей и пишет "Не удаётся открыть указанный файл"
        cell.hyperlink = str(path.resolve())
        cell.font = Font(color=LINK_COLOR, underline="single")
        added += 1
    workbook.save(file_path)
    logger.info("Ссылки на инструкции добавлены в %d ячеек", added)
