"""Логирование: print для текущего вывода и файл-архив в results/logs/."""

from __future__ import annotations

import logging
import sys
from datetime import datetime
from pathlib import Path

from settings import BASE_DIR, BASE_REASON, RESULTS_DIR

LOGS_DIR = RESULTS_DIR / "logs"
FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
_logger = logging.getLogger("mcp_grls")


def setup(stem: str = "mcp_grls") -> Path:
    """Настраивает файловый лог (архив) и возвращает путь к лог-файлу.

    В консоль логгер не пишет: для текущего вывода используется say(),
    чтобы сообщения не дублировались.

    Args:
        stem: Начало имени лог-файла, к нему добавляется дата и время.

    Returns:
        Путь к созданному лог-файлу.
    """
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    path = LOGS_DIR / f"{stem}_{stamp}.log"

    # Собранный exe при перенаправлении вывода остаётся в системной кодировке
    # (cp1251/cp866), а агент пишет наш stdout/stderr в файл как UTF-8 —
    # русские строки превращались в «�». Переводим потоки в UTF-8 до первого say().
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")

    logging.basicConfig(
        level=logging.INFO,
        format=FORMAT,
        datefmt="%H:%M:%S",
        handlers=[logging.FileHandler(path, encoding="utf-8")],
        force=True,
    )
    # Какая базовая папка выбрана: по журналу видно, где лежат файлы
    _logger.info("Базовая папка сервера: %s (%s)", BASE_DIR, BASE_REASON)
    # Сторонние библиотеки логируем только при проблемах
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    return path


def say(message: str, level: int = logging.INFO) -> None:
    """Печатает сообщение в консоль и дублирует его в лог-файл.

    Args:
        message: Текст сообщения (уже отформатированный).
        level: Уровень логирования, по умолчанию INFO.
    """
    print(message, flush=True)
    _logger.log(level, message)
