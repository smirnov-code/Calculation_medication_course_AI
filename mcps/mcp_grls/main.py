"""Полный прогон: названия от LLM и торговые наименования из ГРЛС."""

from __future__ import annotations

import logging
import sys

from app_log import say, setup
from excel_handler import fill_llm_names, has_llm_names
from grls_stage import fill_trade_names
from paths import find_input_file


def main() -> int:
    """Выполняет оба этапа: LLM-названия, затем поиск в ГРЛС.

    Аргументы командной строки: первое число — лимит (0 — обработать весь
    файл). Для этапа LLM это число строк, для этапа ГРЛС — число поисков.

    Returns:
        Код возврата: 0 при успехе, 1 при ошибке (подробности в лог-файле).
    """
    log_path = setup("main")
    log = logging.getLogger("main")
    try:
        limit = int(sys.argv[1]) if len(sys.argv) > 1 else 0
        file_path = find_input_file()
        say(f"[main] лог-файл: {log_path}")
        say(f"[main] файл: {file_path}, лимит: {limit or 'весь файл'}")

        if has_llm_names(file_path):
            say("[main] этап 1 пропущен: столбец 'название от llm' уже заполнен")
            with_names = file_path
        else:
            say("[main] этап 1: получение названий от LLM")
            with_names = fill_llm_names(file_path, limit)

        say("[main] этап 2: поиск торговых наименований в ГРЛС")
        final_path = fill_trade_names(with_names, limit)

        say(f"[main] готово: {final_path}")
        return 0
    except Exception as error:  # падение должно попасть в лог с traceback
        log.exception("прогон остановлен из-за ошибки")
        say(f"[main] ОШИБКА: {error} (подробности в {log_path})", logging.ERROR)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
