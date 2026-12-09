"""MCP-сервер mcp_grls: инструкции и названия препаратов из ГРЛС."""

from __future__ import annotations

import json

from fastmcp import FastMCP

from app_log import setup
from excel_handler import fill_llm_names
from grls_one import process_drug, short_result
from grls_pause import throttle
from grls_stage import fill_trade_names
from llm_tasks import extract_name
from paths import find_input_file

mcp = FastMCP("mcp_grls")

# Лог-файл создаётся один раз на процесс: сессии не смешиваются
_log_ready = False


def _ensure_log() -> None:
    """Настраивает файл-архив логов в results/logs/ при первом вызове."""
    global _log_ready
    if not _log_ready:
        setup("grls")
        _log_ready = True


@mcp.tool
def get_instruction(drug_name: str, maker: str = "") -> str:
    """Найти препарат в ГРЛС и скачать его инструкцию.

    Обрабатывается ровно один препарат за вызов. Строка "Название" ищется
    в Государственном реестре лекарственных средств, подходящий вариант
    выбирает LLM (по названию, форме выпуска и производителю), после чего
    скачивается PDF-инструкция в общую папку results/instructions/.
    БАД сюда не передаются: они отсеиваются раньше, при разборе чека.

    Между вызовами выдерживается пауза: серия запросов подряд приводит
    к ответу сайта 503.

    Args:
        drug_name: Название препарата из чека, например "Алоэ сок 100мл".
        maker: Производитель из чека (помогает выбрать нужную карточку).
            Можно не указывать.

    Returns:
        JSON-строка с полями: found (скачана ли инструкция), query, maker,
        status ("найдено", "не найдено", "вариант не выбран", "сетевая
        ошибка"), variants_count, card_url (ссылка на карточку ГРЛС),
        chosen (выбранный вариант: name, form, reg, holder), instruction
        (путь к PDF от корня сервера, например
        "results\\\\instructions\\\\Алоэ_сок_ЛП-№(007775)-(РГ-RU).pdf"),
        instruction_path (полный путь к файлу), message (пояснение).
        Если вариант выбрать не удалось, добавляется список variants.
    """
    try:
        _ensure_log()
        throttle()
        result = short_result(process_drug(drug_name, maker))
    except Exception as error:  # один сбой не должен ломать сервер
        return json.dumps(
            {"found": False, "query": drug_name, "message": f"ошибка обработки: {error}"},
            ensure_ascii=False,
        )
    return json.dumps(result, ensure_ascii=False)


@mcp.tool
def fill_names_from_excel(file_name: str = "", limit: int = 0) -> str:
    """Заполнить столбец "название от llm" в Excel-файле из папки data/.

    Сервер читает таблицу, колонку с названием препарата ("Номенклатура" или
    "Название") и для каждой строки отправляет название в LLM, чтобы получить
    очищенное наименование для поиска в ГРЛС. Строки с пометкой БАД в колонке
    "отс/рх/бад" пропускаются. Результат сохраняется в папку results/ под
    именем "<исходник>_<дата>_<время>.xlsx" с новым столбцом.

    Args:
        file_name: Имя файла из папки data/, например "test_file.xlsx".
            Пустая строка — взять первый Excel-файл из data/.
        limit: Сколько первых строк обработать. 0 — обработать все строки.

    Returns:
        Строку "Готово. Результат сохранён: {path}" при успехе или
        "Ошибка обработки Excel: {причина}" при сбое.
    """
    try:
        path = find_input_file(file_name or None)
        output = fill_llm_names(path, limit)
    except Exception as error:  # один сбой не должен ломать сервер
        return f"Ошибка обработки Excel: {error}"
    return f"Готово. Результат сохранён: {output}"


@mcp.tool
def fill_trade_names_from_grls(file_name: str = "", limit: int = 0) -> str:
    """Собрать данные из ГРЛС и скачать инструкции для каждой строки Excel.

    Для каждой строки без пометки БАД выполняется поиск на сайте
    grls.rosminzdrav.ru. Найденные варианты пишутся в столбец
    "торговые наименования грлс" в виде JSON (название, МНН, форма выпуска,
    держатель, номер РУ, состояние, routingGuid). Затем LLM выбирает
    подходящий вариант по названию, форме выпуска и производителю, после чего
    открывается карточка препарата: ссылка пишется в столбец "ссылка на
    карточку выбранного llm товара", а инструкция скачивается в
    results/instructions/ и путь попадает в столбец
    "ссылка на скачанную инструкцию". Используется название из столбца
    "название от llm", если он есть, иначе исходное название из файла.

    Инструмент нужен для локальных прогонов на больших таблицах: он вызывает
    то же ядро обработки препарата, что и get_instruction. Между препаратами
    выдерживается пауза, а каждые 10 препаратов — длинная пауза, чтобы снизить
    риск блокировки по IP. Ход работы пишется в results/logs/ и в консоль.

    Args:
        file_name: Имя файла из папки data/ или путь к файлу из results/.
            Пустая строка — взять первый Excel-файл из data/.
        limit: Сколько поисков выполнить. 0 — обработать все строки.

    Returns:
        Строку "Готово. Результат сохранён: {path}" при успехе или
        "Ошибка поиска в ГРЛС: {причина}" при сбое.
    """
    try:
        _ensure_log()
        path = find_input_file(file_name or None)
        output = fill_trade_names(path, limit)
    except Exception as error:  # один сбой не должен ломать сервер
        return f"Ошибка поиска в ГРЛС: {error}"
    return f"Готово. Результат сохранён: {output}"


@mcp.tool
def get_drug_name(raw_name: str) -> str:
    """Определить название препарата для поиска в ГРЛС по строке из чека.

    Из строки вида "Ретинола пальмитат (вит А) 100 тыс.МЕ р-р масляный 10мл"
    возвращается только наименование без формы выпуска и дозировки.

    Args:
        raw_name: Исходная строка с препаратом так, как она записана в чеке.

    Returns:
        Очищенное название препарата или "Ошибка определения названия: {причина}".
    """
    try:
        return extract_name(raw_name)
    except Exception as error:
        return f"Ошибка определения названия: {error}"


if __name__ == "__main__":
    mcp.run()
