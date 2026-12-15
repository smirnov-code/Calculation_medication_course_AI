"""Точка входа GUI: запуск окна расчёта курса лекарств."""

from __future__ import annotations

import sys
from pathlib import Path

# Корень проекта добавляем в путь, чтобы пакет gui находился при любом запуске
BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))


def main() -> None:
    """Открывает окно расчёта; тяжёлую обработку выполняет отдельный процесс агента."""
    from gui.app import run

    run()


if __name__ == "__main__":
    main()

