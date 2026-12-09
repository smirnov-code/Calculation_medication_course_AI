"""Настройки сервера mcp_grls: пути, доступ к LLM и колонки Excel."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv


def _base_dir() -> tuple[Path, str]:
    """Определяет базовую папку сервера (данные, результаты, .env).

    Порядок выбора:
    1. Переменная окружения CRM_HOME — корень установленной программы,
       тогда база путей: <CRM_HOME>\\mcps\\mcp_grls.
    2. Запуск из собранного exe (sys.frozen) без CRM_HOME — папка
       mcps\\mcp_grls рядом с программой, если она существует.
    3. Папка самого модуля: запуск из исходников (прежнее поведение) или
       exe без CRM_HOME, когда папки релиза рядом нет.

    Returns:
        Пару (базовая папка, причина выбора для журнала).
    """
    home = os.getenv("CRM_HOME", "").strip()
    if home:
        return Path(home) / "mcps" / "mcp_grls", "CRM_HOME задан"
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        # Раскладка релиза: exe в CRM_HOME\\mcp_grls_server\\, данные в
        # CRM_HOME\\mcps\\mcp_grls. Проверяем оба уровня подъёма от папки exe:
        # один (CRM_HOME рядом) и два (если exe лежит глубже).
        for candidate in (
            exe_dir.parent / "mcps" / "mcp_grls",
            exe_dir.parent.parent / "mcps" / "mcp_grls",
        ):
            if candidate.is_dir():
                return candidate, "CRM_HOME не задан, exe: папка релиза найдена"
        return Path(__file__).resolve().parent, "CRM_HOME не задан, exe: папка релиза не найдена"
    return Path(__file__).resolve().parent, "CRM_HOME не задан, запуск из исходников"


# Базовые папки проекта и причина выбранной базы (пишется в журнал)
BASE_DIR, BASE_REASON = _base_dir()
DATA_DIR = BASE_DIR / "data"
RESULTS_DIR = BASE_DIR / "results"

# Переменные окружения из файла .env в базовой папке
load_dotenv(BASE_DIR / ".env")

# Доступ к OpenAI-совместимому API proxyapi.ru
PROXYAPI_KEY = os.getenv("PROXYAPI_KEY", "").strip()
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.proxyapi.ru/openai/v1").strip().rstrip("/")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini").strip()

# Таймаут одного запроса и число повторов (капча и сеть бывают капризными)
LLM_TIMEOUT = 60.0
LLM_ATTEMPTS = 10
LLM_PAUSE = 1.5

# Колонки Excel: возможные названия колонки с препаратом и метка БАД
NAME_COLUMNS = ("Номенклатура", "Название")
MARKER_COLUMN = "отс/рх/бад"
BAD_MARK = "бад"
LLM_COLUMN = "название от llm"

# Этап ГРЛС: столбец с торговыми наименованиями и паузы (защита от бана)
GRLS_COLUMN = "торговые наименования грлс"
CARD_COLUMN = "ссылка на карточку выбранного llm товара"
INSTR_COLUMN = "ссылка на скачанную инструкцию"
INSTRUCTIONS_DIR = RESULTS_DIR / "instructions"
MAKER_COLUMN = "Производитель"

# Паузы между препаратами и между группами: при частых запросах сайт
# отвечает 503, поэтому интервалы заметно больше, чем в браузере у человека
GRLS_PAUSE_MIN = 5.0
GRLS_PAUSE_MAX = 10.0
GRLS_GROUP_SIZE = 10
GRLS_GROUP_PAUSE_MIN = 60.0
GRLS_GROUP_PAUSE_MAX = 120.0
