"""Пример вызова mcp_grls из кода агента.

Агент не импортирует модули сервера: он общается с ним по протоколу MCP.
Клиент поднимает server.py отдельным процессом и вызывает инструмент
get_instruction. Сервер запускается тем же интерпретатором .venv из корня
проекта, что и всё остальное в разработке (единое окружение, ROOT-004).

Зависимости — в корневом requirements.txt (fastmcp и прочее).
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from fastmcp import Client
from fastmcp.client.transports import PythonStdioTransport

# Папка этого MCP: пути считаем от файла, без хардкода
MCP_DIR = Path(__file__).resolve().parent
SERVER_SCRIPT = MCP_DIR / "server.py"
# Интерпретатор — единое окружение разработки .venv в корне проекта (ROOT-004)
SERVER_PYTHON = MCP_DIR.parent.parent / ".venv" / "Scripts" / "python.exe"


async def fetch_instruction(drug_name: str, maker: str = "") -> dict[str, Any]:
    """Запрашивает у сервера инструкцию для одного препарата.

    Args:
        drug_name: Название препарата из чека, например "Алоэ сок 100мл".
        maker: Производитель из чека (необязательно).

    Returns:
        Словарь-ответ сервера: found, query, status, card_url, chosen,
        instruction (путь от корня сервера), instruction_path (полный путь)
        и message. При сбое — словарь с found = False и текстом ошибки.
    """
    transport = PythonStdioTransport(
        script_path=str(SERVER_SCRIPT),
        python_cmd=str(SERVER_PYTHON),
    )
    async with Client(transport) as client:
        result = await client.call_tool(
            "get_instruction",
            {"drug_name": drug_name, "maker": maker},
            timeout=900,  # сервер может ждать снятия ограничения 503
        )
    raw = result.data
    # Инструмент возвращает JSON-строку: разбираем в словарь
    return json.loads(raw) if isinstance(raw, str) else dict(raw or {})


def get_instruction(drug_name: str, maker: str = "") -> dict[str, Any]:
    """Синхронная обёртка: удобна там, где нет asyncio.

    Args:
        drug_name: Название препарата из чека.
        maker: Производитель из чека (необязательно).

    Returns:
        Ответ сервера в виде словаря.
    """
    return asyncio.run(fetch_instruction(drug_name, maker))


if __name__ == "__main__":
    answer = get_instruction("Алоэ сок")
    print(json.dumps(answer, ensure_ascii=False, indent=2))
    print("PDF существует:", Path(answer.get("instruction_path") or "").exists())
