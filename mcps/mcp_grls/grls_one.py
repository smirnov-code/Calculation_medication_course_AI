"""Ядро ГРЛС: обработка одного препарата от поиска до скачанной инструкции.

Модуль ничего не знает про Excel. Его вызывают два адаптера:
- server.py — MCP-инструмент для одного препарата;
- grls_stage.py — пакетный прогон по строкам таблицы.
Логика поиска, выбора варианта, карточки и скачивания живёт только здесь.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from app_log import say
from grls_card import fetch_instruction
from grls_client import STATUS_EMPTY, STATUS_NETWORK, STATUS_RESULTS, search
from grls_parser import found_total, variants
from grls_pause import wait
from grls_select import choose
from settings import RESULTS_DIR

# Понятные человеку итоги обработки одного препарата
STATUS_FOUND = "найдено"
STATUS_UNSELECTED = "вариант не выбран"
STATUS_NETWORK_ERROR = "сетевая ошибка"


def instruction_link(path: Path | None) -> str:
    """Возвращает путь к инструкции относительно корня проекта.

    Именно такой путь попадает в Excel: results\\instructions\\файл.pdf.

    Args:
        path: Путь к скачанному PDF или None.

    Returns:
        Относительный путь строкой или пустая строка, если файла нет.
    """
    if path is None:
        return ""
    try:
        return str(path.relative_to(RESULTS_DIR.parent))
    except ValueError:
        return str(path)


def _empty_result(query: str, maker: str) -> dict[str, Any]:
    """Заготовка ответа для одного препарата.

    Args:
        query: Название, по которому шёл бы поиск.
        maker: Производитель из строки чека.

    Returns:
        Словарь со всеми полями ответа и пустыми значениями.
    """
    return {
        "found": False,
        "query": query,
        "maker": maker,
        "status": STATUS_EMPTY,
        "variants_count": 0,
        "variants": [],
        "chosen": None,
        "card_url": "",
        "instruction": "",
        "instruction_path": "",
        "message": "",
    }


# Повторы пустого поиска: сайт иногда отдаёт 0 результатов из-за сбоя,
# поэтому делается одна дополнительная попытка через паузу 30–60 с
EMPTY_PAUSE_MIN = 30.0
EMPTY_PAUSE_MAX = 60.0


def _lookup(query: str) -> tuple[str, list[dict[str, str]], int]:
    """Ищет препарат в ГРЛС и разбирает таблицу результатов.

    Сайт иногда отвечает пустым поиском из-за сбоя: «Аевит» в одном прогоне
    дал 0 результатов, в другом — 7. Если вариантов нет, делается один
    повторный запрос через паузу 30–60 с, и только потом — «не найдено».
    Сетевую ошибку не повторяем: повторы сети уже были внутри search().

    Args:
        query: Название препарата для поиска.

    Returns:
        Тройку (статус поиска, список вариантов, число найденных записей).
    """
    status, html = search(query)
    items = variants(html) if status == STATUS_RESULTS else []
    if status == STATUS_NETWORK or items:
        return status, items, found_total(html)

    say(
        f"[ядро] {query}: пустой поиск ({status}), "
        f"повтор через {EMPTY_PAUSE_MIN:.0f}–{EMPTY_PAUSE_MAX:.0f} с",
        logging.WARNING,
    )
    wait(EMPTY_PAUSE_MIN, EMPTY_PAUSE_MAX, "повтор пустого поиска ГРЛС")
    status, html = search(query)
    items = variants(html) if status == STATUS_RESULTS else []
    return status, items, found_total(html)


def process_drug(name: str, maker: str = "") -> dict[str, Any]:
    """Находит препарат в ГРЛС и скачивает его инструкцию.

    Порядок работы: поиск по торговому наименованию, разбор таблицы результатов,
    выбор подходящего варианта силами LLM (название, форма выпуска,
    производитель), открытие карточки препарата и скачивание PDF-инструкции.
    Если поиск не дал ни одного варианта, он один раз повторяется через паузу
    30–60 с (см. _lookup). Карточка и PDF кэшируются по routingGuid, поэтому
    повторный запрос той же записи реестра (например, другой объём упаковки)
    не тратит запросы к сайту.

    Args:
        name: Название препарата для поиска (например, "Алоэ сок").
        maker: Производитель из строки чека, может быть пустым.

    Returns:
        Словарь с результатом: found, query, maker, status, variants_count,
        variants (полный список из реестра), chosen (выбранный вариант),
        card_url (ссылка на карточку), instruction (путь к PDF относительно
        корня проекта), instruction_path (полный путь к PDF) и message.
    """
    query = (name or "").strip()
    result = _empty_result(query, (maker or "").strip())
    if not query:
        result["message"] = "пустое название препарата"
        return result

    status, items, total = _lookup(query)
    if status == STATUS_NETWORK:
        result["status"] = STATUS_NETWORK_ERROR
        result["message"] = "сайт ГРЛС недоступен, попробуйте позже"
        say(f"[ядро] {query}: сайт недоступен", logging.ERROR)
        return result

    result["variants"] = items
    result["variants_count"] = total or len(items)
    say(f"[ядро] {query}: {status}, всего найдено {total}, вариантов {len(items)}")
    if not items:
        result["status"] = status
        result["message"] = "в реестре ничего не найдено" if status == STATUS_EMPTY else status
        return result

    try:
        number = choose(query, result["maker"], items)
    except Exception as error:  # сбой LLM не должен ломать обработку
        say(f"[выбор] {query}: ошибка LLM — {error}", logging.ERROR)
        number = 0
    if not number:
        result["status"] = STATUS_UNSELECTED
        result["message"] = "LLM не выбрала подходящий вариант"
        say(f"[выбор] {query}: подходящий вариант не найден")
        return result

    item = items[number - 1]
    result["chosen"] = {
        "name": item["name"],
        "form": item["form"],
        "reg": item["reg"],
        "holder": item["holder"],
    }
    result["status"] = STATUS_FOUND
    say(f"[выбор] {query}: выбран {number}. {item['name']} ({item['form']}), РУ {item['reg']}")

    link, pdf = fetch_instruction(item["guid"], query)
    result["card_url"] = link
    result["instruction"] = instruction_link(pdf)
    result["instruction_path"] = str(pdf) if pdf else ""
    result["found"] = bool(pdf)
    result["message"] = "инструкция скачана" if pdf else "инструкция не найдена на сайте"
    return result


def short_result(result: dict[str, Any]) -> dict[str, Any]:
    """Готовит компактный ответ для MCP: без полного списка вариантов.

    Список вариантов добавляется только тогда, когда выбрать не удалось:
    по нему агент может уточнить запрос.

    Args:
        result: Полный результат process_drug.

    Returns:
        Словарь с основными полями результата.
    """
    keys = (
        "found",
        "query",
        "maker",
        "status",
        "variants_count",
        "card_url",
        "chosen",
        "instruction",
        "instruction_path",
        "message",
    )
    short = {key: result.get(key) for key in keys}
    if not result.get("chosen"):
        short["variants"] = result.get("variants") or []
    return short
