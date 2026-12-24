"""Обработка Excel-файлов с препаратами: выбор файла, разметка и сохранение результата."""

from datetime import datetime
from pathlib import Path

import pandas as pd

from agent_log import AGENT_HOME, get_logger
from excel_styles import apply_instruction_links, style_result_file
from llm_course import course_for_pdf
from mcp_client import get_instructions

logger = get_logger("agent.excel")

# Пути берём у app_log: в собранном exe это <CRM_HOME>\agent, иначе папка модуля.
# data/ может отсутствовать в релизе — Excel пользователь выбирает вручную,
# results/ создаёт save_result.
DATA_DIR = AGENT_HOME / "data"
RESULTS_DIR = AGENT_HOME / "results"

# Колонки результата и заглушка, пока инструкция не получена
INSTRUCTION_COLUMN = "Инструкция"
COURSE_COLUMN = "Курс"
SECTION_COLUMN = "Текст для LLM"
PLACEHOLDER_TEXT = "Здесь будет инструкция"

# Типы препаратов: БАД инструкцию не имеют, остальные ищутся в ГРЛС через MCP.
# В файлах тип встречается и по-русски (отс/рх/бад), и латиницей (OTC/RX/BAD)
BAD_KEYS = {"бад", "bad"}
GRLS_KEYS = {"отс", "otc", "рх", "rx"}
TYPE_KEYS = BAD_KEYS | GRLS_KEYS
COURSE_BAD = "Сеть"

# Возможные названия колонок в исходных файлах
TYPE_COLUMN_HINTS = ("отс", "рх", "rx", "бад")
NAME_COLUMNS = ("номенклатура", "название")
MAKER_COLUMN = "производитель"

# Ключ в df.attrs: номер строки листа -> путь к скачанному PDF (для кликабельной ссылки)
INSTRUCTION_LINKS_ATTR = "instruction_links"


def list_excel_files() -> list[Path]:
    """Возвращает отсортированный список всех файлов .xlsx из папки data/."""
    return sorted(DATA_DIR.glob("*.xlsx"))


def select_file() -> Path:
    """Показывает нумерованный список .xlsx из data/ и возвращает путь выбранного файла.

    Returns:
        Путь к выбранному файлу.

    Raises:
        FileNotFoundError: Если в папке data/ нет файлов .xlsx.
    """
    files = list_excel_files()
    if not files:
        raise FileNotFoundError(f"В папке {DATA_DIR} нет файлов .xlsx")

    logger.info("В папке data/ найдено файлов: %d", len(files))
    print("Доступные файлы:")
    for number, file_path in enumerate(files, start=1):
        print(f"  {number}. {file_path.name}")

    while True:
        raw_answer = input(f"Введите номер файла (1-{len(files)}): ").strip()
        if raw_answer.isdigit() and 1 <= int(raw_answer) <= len(files):
            chosen = files[int(raw_answer) - 1]
            logger.info("Пользователь выбрал файл: %s", chosen.name)
            return chosen
        print("Некорректный ввод: нужно число из списка. Попробуйте ещё раз.")
        logger.warning("Некорректный ввод номера файла: «%s»", raw_answer)


def _text_value(value: object) -> str:
    """Приводит значение ячейки к строке без пробелов по краям; NaN превращается в пустую строку."""
    if value is None or pd.isna(value):
        return ""
    return str(value).strip()


def _type_key(value: object) -> str:
    """Возвращает ключ типа препарата: нижний регистр без пробелов по краям."""
    return _text_value(value).lower()


def _is_type_column(series: pd.Series) -> bool:
    """Проверяет, что все непустые значения колонки — это типы отс/рх/бад."""
    values = {_type_key(value) for value in series.dropna().unique()}
    return bool(values) and values.issubset(TYPE_KEYS)


def find_type_column(df: pd.DataFrame) -> str:
    """Находит колонку с типами препаратов: сначала по имени, затем по значениям."""
    for column in df.columns:
        name = str(column).strip().lower()
        if any(hint in name for hint in TYPE_COLUMN_HINTS):
            return column
    for column in df.columns:
        if _is_type_column(df[column]):
            return column
    raise ValueError("Не найдена колонка с типами (отс, рх или бад)")


def find_name_column(df: pd.DataFrame) -> str:
    """Находит колонку с названием препарата («Номенклатура» или «Название»)."""
    for column in df.columns:
        if str(column).strip().lower() in NAME_COLUMNS:
            return column
    raise ValueError("Не найдена колонка с названием препарата (Номенклатура или Название)")


def find_maker_column(df: pd.DataFrame) -> str | None:
    """Возвращает колонку с производителем, если она есть в таблице, иначе None."""
    for column in df.columns:
        if str(column).strip().lower() == MAKER_COLUMN:
            return column
    return None


def process_excel(file_path: Path) -> pd.DataFrame:
    """Читает Excel и размечает строки: ищет инструкции в ГРЛС и заполняет курс.

    Для БАД инструкция не ищется: в колонке остаётся заглушка, в курсе — «Сеть».
    Для остальных типов вызывается MCP-инструмент get_instruction сервера
    mcp_grls, а в колонку с инструкцией пишется имя скачанного PDF. Полные пути
    складываются в df.attrs, чтобы при сохранении поставить кликабельные ссылки.

    Курс по инструкции считает LLM: модель находит раздел о дозах и делит объём
    упаковки на максимальную обычную суточную дозу. Текст, ушедший в модель,
    пишется в колонку «Текст для LLM», повторные инструкции берутся из кэша.

    Args:
        file_path: Путь к исходному Excel-файлу.

    Returns:
        Таблица с колонками «Инструкция», «Курс» и «Текст для LLM».
    """
    logger.info("Читаю файл: %s", file_path)
    df = pd.read_excel(file_path)
    # Убираем полностью пустые строки, которые Excel часто оставляет в конце листа
    df = df.dropna(how="all").reset_index(drop=True)
    logger.info("Строк после чистки пустых: %d", len(df))

    type_column = find_type_column(df)
    name_column = find_name_column(df)
    maker_column = find_maker_column(df)
    logger.info(
        "Колонки: тип — «%s», название — «%s», производитель — %s",
        type_column,
        name_column,
        f"«{maker_column}»" if maker_column else "нет в файле",
    )

    instructions = [""] * len(df)
    courses = [""] * len(df)
    sections = [""] * len(df)
    links: dict[int, str] = {}
    queries: list[tuple[str, str]] = []
    query_rows: list[int] = []
    # Строки, где нужно посчитать курс по PDF: (номер строки df, упаковка, путь)
    course_tasks: list[tuple[int, str, str]] = []

    for index, raw_type in enumerate(df[type_column]):
        key = _type_key(raw_type)
        # Номер строки в листе: +1 шапка и +1 нумерация Excel с единицы
        row_number = index + 2
        if key in BAD_KEYS:
            instructions[index] = PLACEHOLDER_TEXT
            courses[index] = COURSE_BAD
            logger.info("Строка %d: БАД, инструкция из сети, курс «%s»", row_number, COURSE_BAD)
            continue
        if key not in GRLS_KEYS:
            logger.warning("Строка %d: тип «%s» не распознан, строка без инструкции", row_number, key)
            continue
        name = _text_value(df.at[index, name_column])
        if not name:
            logger.warning("Строка %d: пустое название препарата, пропускаю", row_number)
            continue
        maker = _text_value(df.at[index, maker_column]) if maker_column else ""
        queries.append((name, maker))
        query_rows.append(index)

    if queries:
        logger.info("Запрашиваю инструкции через MCP mcp_grls: препаратов — %d", len(queries))
        answers = get_instructions(queries)
        for index, answer in zip(query_rows, answers):
            row_number = index + 2
            pdf_path = _text_value(answer.get("instruction_path"))
            if answer.get("found") and pdf_path and Path(pdf_path).exists():
                instructions[index] = Path(pdf_path).name
                links[row_number] = pdf_path
                pack = _text_value(df.at[index, name_column])
                course_tasks.append((index, pack, pdf_path))
                continue
            instructions[index] = PLACEHOLDER_TEXT
            logger.warning(
                "Строка %d: инструкция не получена — %s",
                row_number,
                answer.get("message") or answer.get("status") or "нет ответа сервера",
            )
    else:
        logger.info("Препаратов для поиска в ГРЛС нет: все строки БАД или пустые")

    if course_tasks:
        logger.info("Считаю курс через LLM: строк — %d", len(course_tasks))
        total_courses = len(course_tasks)
        for number, (index, pack, pdf_path) in enumerate(course_tasks, start=1):
            answer = course_for_pdf(Path(pdf_path), pack)
            days = answer.get("course_days_min") or ""
            courses[index] = days
            sections[index] = answer.get("section") or ""
            logger.info(
                "Строка %d: минимальный обычный курс — %s",
                index + 2,
                f"{days} дней" if days else "не определён",
            )
            # Прогресс для окна: сколько позиций уже просчитано из общего числа
            print(f"@@PROGRESS@@ courses {number} {total_courses}", flush=True)

    else:
        logger.info("Считать курсы через LLM не нужно: PDF-инструкций нет")

    df[INSTRUCTION_COLUMN] = instructions
    df[COURSE_COLUMN] = courses
    df[SECTION_COLUMN] = sections
    df.attrs[INSTRUCTION_LINKS_ATTR] = links
    return df


def save_result(df: pd.DataFrame, original_file: Path) -> Path:
    """Сохраняет результат в results/, оформляет шапку и ставит ссылки на инструкции.

    Args:
        df: Размеченная таблица.
        original_file: Исходный файл, из имени которого строится имя результата.

    Returns:
        Путь к сохранённому файлу.
    """
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = RESULTS_DIR / f"{original_file.stem}_result_{stamp}.xlsx"
    df.to_excel(target, index=False)
    style_result_file(target)

    links = df.attrs.get(INSTRUCTION_LINKS_ATTR) or {}
    apply_instruction_links(target, links, INSTRUCTION_COLUMN)
    logger.info("Файл сохранён: %s, кликабельных ссылок: %d", target.name, len(links))
    return target
