"""Локальный прогон этапа ГРЛС: поиск торговых наименований в реестре."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from app_log import say, setup
from grls_stage import fill_trade_names
from paths import find_input_file


def main() -> int:
    """Запускает поиск по ГРЛС и дублирует ход работы в лог-файл.

    Аргументы командной строки: первое число — сколько поисков выполнить
    (по умолчанию все), второй аргумент — путь к Excel-файлу.

    Returns:
        Код возврата: 0 при успехе, 1 при ошибке (подробности в лог-файле).
    """
    log_path = setup("grls")
    log = logging.getLogger("run_grls")
    try:
        limit = int(sys.argv[1]) if len(sys.argv) > 1 else 0
        file_path = Path(sys.argv[2]) if len(sys.argv) > 2 else find_input_file()
        say(f"[run] лог-файл: {log_path}")
        say(f"[run] файл: {file_path}, лимит поисков: {limit or 'все'}")
        output = fill_trade_names(file_path, limit)
        say(f"[run] готово: {output}")
        return 0
    except Exception as error:  # падение должно попасть в лог с traceback
        log.exception("прогон остановлен из-за ошибки")
        say(f"[run] ОШИБКА: {error} (подробности в {log_path})", logging.ERROR)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
