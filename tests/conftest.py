"""Общая настройка тестов (ROOT-010): пути импортов, заглушка fastmcp и песочница.

Тесты идут без сети и без ключа: HTTP-запросы подменяются в самих тестах, а здесь
готовится окружение — плоские импорты агента и сервера ГРЛС должны находиться,
а файлы (журналы, результаты, .env) — не попадать в папки проекта.
"""

from __future__ import annotations

import atexit
import os
import sys
import tempfile
import types
from pathlib import Path

# Корень проекта: этот файл лежит в <корень>\tests
ROOT = Path(__file__).resolve().parent.parent

# Корень нужен пакету gui (from gui.config import ...): консольный pytest.exe
# текущую папку в sys.path не добавляет, в отличие от python -m pytest (ROOT-011);
# дальше — плоские импорты агента (from agent_log import ...) и модули сервера ГРЛС
for _folder in (ROOT, ROOT / "agent", ROOT / "mcps" / "mcp_grls"):
    if str(_folder) not in sys.path:
        sys.path.insert(0, str(_folder))

# Песочница вместо корня программы: agent_log строит от CRM_HOME папки logs, data и results,
# поэтому после прогона в проекте ничего не появляется и git status остаётся чистым
_SANDBOX = tempfile.TemporaryDirectory(prefix="calc_tests_")
atexit.register(_SANDBOX.cleanup)
os.environ["CRM_HOME"] = _SANDBOX.name
# Ключ из окружения разработчика не должен влиять на тесты: они задают его сами
os.environ.pop("PROXYAPI_KEY", None)


def _install_fastmcp_stub() -> None:
    """Подменяет fastmcp лёгкой заглушкой: в requirements-test.txt его нет.

    agent\\mcp_client.py импортирует Client и транспорты на уровне модуля, поэтому
    без заглушки не импортируется excel_processor. Сами тесты MCP не запускают:
    вызов заглушки — ошибка, а не тихий пропуск.
    """
    if "fastmcp" in sys.modules:
        return

    def unused(*args, **kwargs):
        """Заглушка вместо класса fastmcp: в тестах MCP не запускается."""
        raise RuntimeError("fastmcp в тестах не используется")

    package = types.ModuleType("fastmcp")
    client = types.ModuleType("fastmcp.client")
    transports = types.ModuleType("fastmcp.client.transports")
    package.Client = unused
    package.client = client
    client.transports = transports
    transports.PythonStdioTransport = unused
    transports.StdioTransport = unused
    sys.modules["fastmcp"] = package
    sys.modules["fastmcp.client"] = client
    sys.modules["fastmcp.client.transports"] = transports


_install_fastmcp_stub()
