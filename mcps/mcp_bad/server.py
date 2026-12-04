"""MCP-сервер mcp_bad: поиск и скачивание инструкций к БАДам."""

from __future__ import annotations

from fastmcp import FastMCP

from search_agent import find_instruction

mcp = FastMCP("mcp_bad")


@mcp.tool
def get_instruction(drug_name: str) -> str:
    """Найти и скачать PDF-инструкцию к БАДу по его названию.

    Поиск идёт через DuckDuckGo: сначала официальный сайт производителя, затем
    домены аптек и справочников (aloeapteka.ru, apteka.ru, ozon.ru, wildberries.ru,
    rlsnet.ru, vidal.ru, piluli.ru), затем любые другие сайты с описанием.
    Первый найденный PDF сохраняется в папку instructions/ под именем препарата.

    Args:
        drug_name: Название препарата или БАДа, например "Магне B6".

    Returns:
        Строку "Инструкция сохранена: {path}" при успехе или
        "Инструкция для '{drug_name}' не найдена." при отсутствии результата.
    """
    try:
        path = find_instruction(drug_name)
    except Exception as error:  # один сбой не должен ломать работу сервера
        return f"Ошибка поиска инструкции для '{drug_name}': {error}"
    if path:
        return f"Инструкция сохранена: {path}"
    return f"Инструкция для '{drug_name}' не найдена."


if __name__ == "__main__":
    mcp.run()
