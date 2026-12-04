"""Локальный тестовый запуск обработки Excel из командной строки."""

from __future__ import annotations

import shutil
from pathlib import Path

from excel_handler import process_excel
from search_agent import INSTRUCTIONS_DIR

# Папка с входными файлами
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"


def clear_instructions() -> None:
    """Очищает папку instructions/ перед новым прогоном тестов."""
    INSTRUCTIONS_DIR.mkdir(parents=True, exist_ok=True)
    for item in INSTRUCTIONS_DIR.iterdir():
        if item.name == ".gitkeep":  # служебный файл не удаляем
            continue
        if item.is_file():
            item.unlink()
        elif item.is_dir():
            shutil.rmtree(item, ignore_errors=True)
    print(f"[main] папка инструкций очищена: {INSTRUCTIONS_DIR}")


def find_input_file() -> Path:
    """Возвращает первый Excel-файл из папки data/."""
    if not DATA_DIR.exists():
        raise FileNotFoundError(f"Папка с данными не найдена: {DATA_DIR}")
    files = sorted(DATA_DIR.glob("*.xlsx"))
    if not files:
        raise FileNotFoundError(f"В папке '{DATA_DIR}' нет Excel-файлов")
    return files[0]


def main() -> None:
    """Полный локальный прогон: очистка папки, выбор файла, обработка строк."""
    print("[main] старт локального теста mcp_bad")
    clear_instructions()
    file_path = find_input_file()
    print(f"[main] обрабатываю файл: {file_path}")
    process_excel(file_path)
    print("[main] локальный тест завершён")


if __name__ == "__main__":
    main()

