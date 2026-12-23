"""Мост GUI → агент: считает Excel без диалога выбора файла.

Запускается интерпретатором .venv из корня проекта (единое окружение
разработки, ROOT-004), поэтому видит pandas, fastmcp и PDF-модули. Окно
передаёт путь аргументом --file и получает итог по маркерам в stdout.
Код агента не меняется: вызываются его же process_excel и save_result.
"""

from __future__ import annotations

import argparse
import os
import sys
import traceback
from pathlib import Path

# Маркеры должны совпадать с gui/runner.py
MARK_RESULT = "@@RESULT@@"
MARK_LOG = "@@LOG@@"
MARK_ERROR = "@@ERROR@@"
MARK_DONE = "@@DONE@@"


def _agent_dir() -> Path:
    """Возвращает папку с модулями агента.

    В исходниках это соседняя папка agent/, в собранном exe модули агента
    уже внутри бандла, поэтому путь нужен только как рабочая папка.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent / "agent"


AGENT_DIR = _agent_dir()


def _force_utf8() -> None:
    """Переводит stdout и stderr в UTF-8 до первых печатей моста.

    Собранный exe при перенаправлении вывода остаётся в системной кодировке
    (cp1251/cp866), а окно читает stdout как UTF-8 — русский текст и пути
    в маркерах превращаются в «�». Поэтому кодировку чиним сразу на входе,
    не дожидаясь app_log.setup().
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    """Размечает Excel через agent/excel_processor.py и сохраняет результат.

    Returns:
        Код возврата: 0 — успех, 1 — ошибка расчёта, 2 — файл не найден,
        3 — не удалось загрузить модули агента.
    """
    _force_utf8()
    parser = argparse.ArgumentParser(description="Расчёт курса по Excel без диалога выбора файла.")
    parser.add_argument("--file", required=True, help="Путь к Excel-файлу (.xlsx или .xlsm)")
    args = parser.parse_args()

    file_path = Path(args.file).expanduser().resolve()
    if not file_path.exists():
        print(MARK_ERROR + f"Файл не найден: {file_path}", flush=True)
        print(MARK_DONE + "2", flush=True)
        return 2

    # Собранный exe: данные (журналы, результаты, .env) кладём рядом с программой,
    # а не во временную папку распаковки PyInstaller. В исходниках переменную
    # уже выставил gui/runner.py, поэтому setdefault ничего не ломает.
    if getattr(sys, "frozen", False):
        os.environ.setdefault("CRM_HOME", str(Path(sys.executable).resolve().parent.parent))

    # В исходниках модули агента лежат рядом: путь добавляем до импорта.
    # В собранном exe они уже внутри бандла, и sys.path трогать не нужно.
    if not getattr(sys, "frozen", False):
        sys.path.insert(0, str(AGENT_DIR))
    try:
        from app_log import setup
        from excel_processor import process_excel, save_result
    except Exception as error:  # сломанное окружение агента: покажем причину в окне
        traceback.print_exc()
        print(MARK_ERROR + f"Не удалось загрузить модули агента: {error}", flush=True)
        print(MARK_DONE + "3", flush=True)
        return 3

    log_file = setup("agent")
    print(MARK_LOG + str(log_file), flush=True)
    try:
        df = process_excel(file_path)
        target = save_result(df, file_path)
    except Exception as error:  # ошибку показываем и в окне, и в traceback журнала
        traceback.print_exc()
        print(MARK_ERROR + f"{type(error).__name__}: {error}", flush=True)
        print(MARK_DONE + "1", flush=True)
        return 1

    print(MARK_RESULT + str(target), flush=True)
    print(MARK_DONE + "0", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
