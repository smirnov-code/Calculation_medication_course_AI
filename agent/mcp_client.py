"""Клиент к MCP-серверу mcp_grls: поиск препарата в ГРЛС и скачивание инструкции.

Сервер не импортируется: агент общается с ним по протоколу MCP. Клиент поднимает
сервер отдельным процессом: в собранной программе — тот же exe агента с ключом
--mcp-server (ROOT-007), при запуске из исходников — server.py на интерпретаторе
единого окружения разработки (.venv в корне проекта, ROOT-004). Все запросы идут
в одной сессии, иначе внутренние паузы сервера (защита от 503) сбрасываются при
каждом перезапуске процесса.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

from fastmcp import Client
from fastmcp.client.transports import PythonStdioTransport, StdioTransport

from agent_log import AGENT_HOME, CRM_HOME, LOGS_DIR, get_logger

logger = get_logger("agent.mcp_grls")

# Пути к MCP. В собранном exe Path(__file__) ведёт во временную папку распаковки,
# поэтому корень программы берём из CRM_HOME: данные сервера лежат в
# <CRM_HOME>\mcps\mcp_grls, а сам сервер поднимается тем же exe агента с ключом
# --mcp-server (ROOT-007). Без переменной (запуск из исходников) всё считаем
# от файла агента, как раньше.
PROJECT_ROOT = Path(CRM_HOME) if CRM_HOME else AGENT_HOME.parent
MCPS_DIR = PROJECT_ROOT / "mcps"
GRLS_DIR = MCPS_DIR / "mcp_grls"
GRLS_SERVER = GRLS_DIR / "server.py"
# Интерпретатор запуска из исходников — единое окружение разработки .venv
# в корне проекта (ROOT-004); в собранной программе не используется
DEV_PYTHON = PROJECT_ROOT / ".venv" / "Scripts" / "python.exe"
# Ключ, с которым exe агента запускает MCP-сервер ГРЛС (ROOT-007)
MCP_SERVER_FLAG = "--mcp-server"

# Баннер и rich-логи сервера в консоли агента не нужны: PowerShell красит stderr
# красным, а сообщения сервера идут именно туда. Выключаем на стороне процесса.
SERVER_ENV = {
    "FASTMCP_SHOW_SERVER_BANNER": "false",
    "FASTMCP_ENABLE_RICH_LOGGING": "false",
}
# Всё, что сервер пишет в stderr, складываем в файл, а не в консоль
SERVER_STDERR_LOG = LOGS_DIR / "mcp_grls_server_stderr.log"

# Сервер может ждать снятия ограничения 503, поэтому таймаут вызова большой
CALL_TIMEOUT = 900.0


def _resolve_server_launch() -> tuple[Path, list[str], str, str]:
    """Выбирает, чем запускать сервер mcp_grls: тем же exe с --mcp-server или server.py на .venv.

    Функция чистая: ничего не запускает, не логирует и не создаёт папки.

    Returns:
        Кортеж: программа запуска (тот же exe агента или интерпретатор .venv),
        её аргументы, вид запуска ("exe" или "venv") и причина выбора для журнала.

    Raises:
        FileNotFoundError: Если не найдено ни exe с режимом сервера, ни
            интерпретатор .venv с server.py; в тексте перечислено всё, что искали.
    """
    if CRM_HOME and getattr(sys, "frozen", False):
        reason = f"CRM_HOME задан, сервер поднимает тот же exe {sys.executable} с ключом {MCP_SERVER_FLAG}"
        return Path(sys.executable), [MCP_SERVER_FLAG], "exe", reason
    if GRLS_SERVER.exists() and DEV_PYTHON.exists():
        reason = f"запуск из исходников, берём server.py на {DEV_PYTHON}"
        return DEV_PYTHON, [str(GRLS_SERVER)], "venv", reason
    raise FileNotFoundError(
        "Не найден запуск сервера mcp_grls. Искали:\n"
        f"  exe агента с ключом {MCP_SERVER_FLAG} (нужен заданный CRM_HOME): {sys.executable}\n"
        f"  server.py сервера: {GRLS_SERVER}\n"
        f"  интерпретатор .venv проекта: {DEV_PYTHON}"
    )


def _make_transport() -> StdioTransport:
    """Выбирает запуск сервера, пишет решение в журнал и создаёт stdio-транспорт.

    Returns:
        Транспорт: в собранном exe — StdioTransport на тот же exe с ключом
        --mcp-server, при запуске из исходников — PythonStdioTransport на
        интерпретаторе .venv из корня проекта.

    Raises:
        FileNotFoundError: Если не найдено ни exe с режимом сервера, ни
            server.py с интерпретатором .venv проекта.
    """
    command, args, kind, reason = _resolve_server_launch()
    SERVER_STDERR_LOG.parent.mkdir(parents=True, exist_ok=True)
    logger.info("MCP mcp_grls: вид запуска %s — %s", kind, reason)
    if kind == "exe":
        # Рабочую папку задаём явно: иначе сервер унаследует cwd агента
        # (agent_runner) и его относительные записи уедут не туда
        logger.info(
            "MCP mcp_grls: команда %s %s, рабочая папка %s",
            command, " ".join(args), PROJECT_ROOT,
        )
        return StdioTransport(
            command=str(command),
            args=args,
            env={**os.environ, **SERVER_ENV},
            cwd=str(PROJECT_ROOT),
            log_file=SERVER_STDERR_LOG,
        )
    return PythonStdioTransport(
        script_path=str(GRLS_SERVER),
        python_cmd=str(command),
        env={**os.environ, **SERVER_ENV},
        log_file=SERVER_STDERR_LOG,
    )


def _parse_answer(raw: Any, drug_name: str) -> dict[str, Any]:
    """Превращает ответ инструмента (JSON-строку или словарь) в словарь.

    Args:
        raw: Поле data из результата вызова инструмента.
        drug_name: Название препарата — нужно для сообщения об ошибке разбора.

    Returns:
        Словарь-ответ сервера либо словарь с found = False при ошибке разбора.
    """
    try:
        if isinstance(raw, str):
            return json.loads(raw)
        return dict(raw or {})
    except (TypeError, ValueError) as error:
        logger.error("MCP mcp_grls: не разобрать ответ для «%s»: %s", drug_name, error)
        return {"found": False, "query": drug_name, "message": f"ответ не разобран: {error}"}


# Признаки отказа ключа или лимита proxyapi.ru: такую ошибку не глотаем,
# а останавливаем прогон — окно покажет одну понятную строку
FATAL_MARKERS = (
    "ключ proxyapi.ru не принят",
    "превышен лимит запросов proxyapi.ru",
    "proxyapi_key",
    "unauthorized",
    "too many requests",
)
FATAL_CODES = ("401", "403", "429")


def _is_fatal_llm_error(text: str) -> bool:
    """Проверяет, говорит ли текст об отказе ключа или лимита proxyapi.ru.

    Коды 401/403/429 ищем только в сообщениях об ошибке: в обычном ответе
    сервера они могли бы случайно встретиться в номере РУ или пути.

    Args:
        text: Текст ошибки: ответ инструмента, message сервера или исключение.

    Returns:
        True, если ошибку нельзя глотать и прогон надо остановить.
    """
    low = (text or "").lower()
    if any(marker in low for marker in FATAL_MARKERS):
        return True
    if "ошибк" in low:
        return any(code in low for code in FATAL_CODES)
    return False


async def _clean_name(client: Client, raw_name: str) -> str:
    """Просит LLM-инструмент сервера очистить название для поиска в ГРЛС.

    Без очистки поиск получает строку с дозировкой ("Алоэ сок 100мл") и ничего
    не находит: реестр ищет по торговому наименованию.

    Args:
        client: Открытая сессия клиента.
        raw_name: Строка из чека, например "Алоэ сок 100мл".

    Returns:
        Очищенное название либо исходная строка, если очистка не удалась.
    """
    try:
        result = await client.call_tool("get_drug_name", {"raw_name": raw_name}, timeout=CALL_TIMEOUT)
        cleaned = str(result.data or "").strip()
    except Exception as error:  # сбой LLM не должен ломать прогон
        if _is_fatal_llm_error(str(error)):
            raise RuntimeError(str(error)) from error
        logger.warning("Очистка названия не удалась для «%s»: %s", raw_name, error)
        return raw_name
    # При сбое инструмент возвращает текст, начинающийся со слова "Ошибка"
    if not cleaned or cleaned.startswith("Ошибка"):
        # Отказ ключа или лимита — не глотаем: прогон остановится, окно объяснит
        if cleaned and _is_fatal_llm_error(cleaned):
            raise RuntimeError(cleaned)
        logger.warning("Очистка названия не удалась для «%s»: %s", raw_name, cleaned or "пустой ответ")
        return raw_name
    logger.info("Название для поиска: «%s» -> «%s»", raw_name, cleaned)
    return cleaned


async def _fetch_many(queries: list[tuple[str, str]]) -> list[dict[str, Any]]:
    """Запрашивает инструкции по списку препаратов в одной сессии клиента.

    Args:
        queries: Список пар (название препарата, производитель).

    Returns:
        Список ответов сервера в том же порядке, что и queries.
    """
    transport = _make_transport()
    answers: list[dict[str, Any]] = []
    found_count = 0
    async with Client(transport) as client:
        logger.info("MCP mcp_grls: процесс сервера запущен, препаратов в очереди: %d", len(queries))
        for number, (drug_name, maker) in enumerate(queries, start=1):
            logger.info("[%d/%d] ГРЛС: ищу «%s»%s", number, len(queries), drug_name,
                        f" (производитель: {maker})" if maker else "")
            query = await _clean_name(client, drug_name)
            try:
                result = await client.call_tool(
                    "get_instruction",
                    {"drug_name": query, "maker": maker},
                    timeout=CALL_TIMEOUT,
                )
                answer = _parse_answer(result.data, drug_name)
            except Exception as error:  # один сбой не должен ломать весь прогон
                if _is_fatal_llm_error(str(error)):
                    raise RuntimeError(str(error)) from error
                logger.error("[%d/%d] ГРЛС: ошибка вызова для «%s»: %s", number, len(queries), drug_name, error)
                answer = {"found": False, "query": drug_name, "message": f"ошибка вызова: {error}"}
            # Отказ ключа или лимита в ответе сервера останавливает прогон
            if _is_fatal_llm_error(str(answer.get("message") or "")):
                raise RuntimeError(str(answer.get("message")))
            logger.info(
                "[%d/%d] ГРЛС: «%s» — статус: %s, инструкция: %s",
                number, len(queries), drug_name,
                answer.get("status") or ("найдена" if answer.get("found") else "нет"),
                answer.get("instruction_path") or "нет",
            )
            answers.append(answer)
            # Прогресс для окна: сколько инструкций уже найдено из общего числа запросов
            if answer.get("found") and answer.get("instruction_path"):
                found_count += 1
            print(f"@@PROGRESS@@ found {found_count} {len(queries)}", flush=True)
    logger.info("MCP mcp_grls: сессия завершена, процесс сервера остановлен")
    return answers


def get_instructions(queries: list[tuple[str, str]]) -> list[dict[str, Any]]:
    """Синхронно получает инструкции по списку препаратов за одну сессию клиента.

    Args:
        queries: Список пар (название препарата из чека, производитель или "").

    Returns:
        Список словарей-ответов сервера: found, status, instruction_path и message.
    """
    if not queries:
        return []
    return asyncio.run(_fetch_many(queries))


def get_instruction(drug_name: str, maker: str = "") -> dict[str, Any]:
    """Синхронно получает инструкцию для одного препарата.

    Args:
        drug_name: Название препарата из чека, например "Алоэ сок 100мл".
        maker: Производитель из чека (необязательно).

    Returns:
        Словарь-ответ сервера либо словарь с found = False при ошибке.
    """
    return get_instructions([(drug_name, maker)])[0]
