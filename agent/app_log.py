"""Логирование агента: вывод в консоль и файл-архив в папке logs/ на каждую сессию."""

from __future__ import annotations

import logging
import os
import sys
from datetime import datetime
from pathlib import Path

# Базовая папка данных агента: от неё строятся журналы, data, results и поиск .env.
# В собранном exe Path(__file__) указывает во временную папку распаковки PyInstaller
# (_MEIxxxx), поэтому корень программы берём из переменной CRM_HOME: её ставит окно
# (gui/runner.py) и мост (gui/agent_runner.py). Без переменной это запуск из исходников,
# и всё лежит рядом с модулем — прежнее поведение.
CRM_HOME = os.getenv("CRM_HOME", "").strip()
AGENT_HOME = Path(CRM_HOME) / "agent" if CRM_HOME else Path(__file__).resolve().parent
LOGS_DIR = AGENT_HOME / "logs"

FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
DATE_FORMAT = "%H:%M:%S"

# Лог-файл текущей сессии: разные запуски не смешиваются в одном файле
_log_path: Path | None = None


def force_utf8() -> None:
    """Переводит stdout и stderr в UTF-8, не надеясь на переменные окружения.

    В собранном exe (PyInstaller) потоки при перенаправлении в pipe/файл
    остаются в системной кодировке (cp1251/cp866): окно читает вывод агента
    как UTF-8 и получает «�» вместо русских букв, а пути в маркерах
    «@@RESULT@@»/«@@LOG@@» становятся нечитаемыми. reconfigure меняет кодировку
    уже открытого потока; потоки без reconfigure (None) пропускаем.
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")


def setup(stem: str = "agent") -> Path:
    """Настраивает логирование в консоль и в файл logs/<stem>_<дата>_<время>.log.

    Args:
        stem: Начало имени лог-файла, к нему добавляются дата и время.

    Returns:
        Путь к созданному лог-файлу.
    """
    global _log_path
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    log_path = LOGS_DIR / f"{stem}_{stamp}.log"
    _log_path = log_path

    # В собранном exe stdout/stderr при перенаправлении остаются в системной
    # кодировке (cp1251/cp866): окно читает вывод как UTF-8 и получает «�».
    # Поэтому потоки принудительно переводим в UTF-8 (см. force_utf8).
    force_utf8()

    logging.basicConfig(
        level=logging.INFO,
        format=FORMAT,
        datefmt=DATE_FORMAT,
        handlers=[
            logging.StreamHandler(stream=sys.stdout),
            logging.FileHandler(log_path, encoding="utf-8"),
        ],
        force=True,
    )
    # Сразу видно в журнале, откуда взялись пути: из CRM_HOME или из папки модуля
    logging.getLogger("agent").info(
        "Базовая папка агента: %s (CRM_HOME: %s)", AGENT_HOME, CRM_HOME or "не задан"
    )
    # Сторонние библиотеки логируем только при проблемах, иначе шум в консоли
    for noisy in ("httpx", "httpcore", "fastmcp", "mcp", "openpyxl"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    return log_path


def get_logger(name: str) -> logging.Logger:
    """Возвращает логгер, который пишет и в консоль, и в файл текущей сессии.

    Args:
        name: Имя логгера, например "agent.excel".

    Returns:
        Настроенный логгер.
    """
    return logging.getLogger(name)


def session_log_path() -> Path | None:
    """Возвращает путь к лог-файлу текущей сессии или None, если setup() не вызывался."""
    return _log_path
