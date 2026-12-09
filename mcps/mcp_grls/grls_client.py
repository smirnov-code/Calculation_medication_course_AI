"""Клиент поиска по ГРЛС: GET с параметрами и обход клиентской капчи."""

from __future__ import annotations

import logging
import time

import httpx

from app_log import say
from grls_params import HEADERS, SEARCH_URL, build_params, captcha_code, form_field

# Признаки в HTML: блок капчи и таблица результатов
CAPTCHA_MARK = "картинке"
RESULTS_MARK = "qa-result-table"
MAX_ATTEMPTS = 10
PAUSE = 1.0

# Повторы при сетевых сбоях (DNS, таймауты, обрывы)
NETWORK_RETRIES = 3
NETWORK_PAUSE = 5.0

# Сервер отвечает 503, когда ограничивает частоту запросов. В этом случае
# не сдаёмся, а ждём по 10 минут и пробуем снова — сколько потребуется.
BUSY_CODES = {429, 500, 502, 503, 504}
BUSY_PAUSE = 600.0

# Возможные итоги запроса
STATUS_RESULTS = "результаты"
STATUS_CAPTCHA = "капча не пройдена"
STATUS_EMPTY = "не найдено"
STATUS_NETWORK = "сетевая ошибка"


class BusyError(RuntimeError):
    """Сайт временно недоступен: слишком много запросов или работы."""


def _captcha_data(html: str, drug_name: str) -> dict[str, str]:
    """Собирает поля POST для подтверждения капчи.

    Капча проверяется только в браузере, сервер код не сверяет.
    Предварительный GET главной не нужен: проверено, капча проходит и без него.

    Args:
        html: HTML страницы с блоком капчи.
        drug_name: Название препарата для поля "Торговое наименование".

    Returns:
        Словарь полей формы для POST-запроса.
    """
    return {
        "__VIEWSTATE": form_field(html, "__VIEWSTATE"),
        "__VIEWSTATEGENERATOR": form_field(html, "__VIEWSTATEGENERATOR"),
        "__VIEWSTATEENCRYPTED": form_field(html, "__VIEWSTATEENCRYPTED"),
        "__EVENTVALIDATION": form_field(html, "__EVENTVALIDATION"),
        "ctl00$plate$isFS": "0",
        "ctl00$plate$txtTorg": drug_name,
        "ctl00$plate$txtRecordOnPageCount": "50",
        "code": captcha_code(),
        "ctl00$plate$Captcha$captchaSubmit": "Оk",
    }


def _request(drug_name: str) -> tuple[str, str]:
    """Выполняет один поиск без повторов при сетевых сбоях.

    Args:
        drug_name: Название препарата для поиска.

    Returns:
        Пару (статус, html).

    Raises:
        BusyError: Если сайт ответил кодом из BUSY_CODES.
    """
    params = build_params(drug_name)
    with httpx.Client(timeout=60, follow_redirects=True, headers=HEADERS) as client:
        response = client.get(SEARCH_URL, params=params)
        if response.status_code in BUSY_CODES:
            raise BusyError(f"сайт ответил {response.status_code}")
        html = response.text
        for _ in range(MAX_ATTEMPTS):
            if RESULTS_MARK in html:
                return STATUS_RESULTS, html
            if CAPTCHA_MARK not in html:
                return STATUS_EMPTY, html
            data = _captcha_data(html, drug_name)
            answer = client.post(SEARCH_URL, params=params, data=data)
            if answer.status_code in BUSY_CODES:
                raise BusyError(f"сайт ответил {answer.status_code}")
            html = answer.text
            time.sleep(PAUSE)
        return STATUS_CAPTCHA, html


def search(drug_name: str) -> tuple[str, str]:
    """Ищет препарат в ГРЛС по торговому наименованию.

    Сначала GET с параметрами поиска. Если сервер показал капчу, отправляется
    POST с любым кодом (капча клиентская, сервер её не сверяет) и ответ сразу
    содержит таблицу. При ответе 503 выдерживается пауза 10 минут и запрос
    повторяется без ограничения числа ожиданий: сайт сам отпустит. При сетевых
    сбоях (DNS, таймаут) делается три попытки, затем возвращается статус
    "сетевая ошибка", чтобы прогон не прерывался.

    Args:
        drug_name: Название препарата для поиска.

    Returns:
        Пару (статус, html).
    """
    network_failures = 0
    busy_waits = 0
    while True:
        try:
            status, html = _request(drug_name)
            say(f"[грлс] '{drug_name}': {status}")
            return status, html
        except BusyError as error:
            busy_waits += 1
            say(
                f"[грлс] '{drug_name}': {error}, ждём {BUSY_PAUSE / 60:.0f} мин "
                f"(ожидание №{busy_waits})",
                logging.WARNING,
            )
            time.sleep(BUSY_PAUSE)
        except (httpx.HTTPError, OSError) as error:
            network_failures += 1
            say(
                f"[грлс] '{drug_name}': сеть недоступна "
                f"(попытка {network_failures}/{NETWORK_RETRIES}): {error}",
                logging.ERROR,
            )
            if network_failures >= NETWORK_RETRIES:
                say(
                    f"[грлс] '{drug_name}': сетевая ошибка после {NETWORK_RETRIES} попыток",
                    logging.ERROR,
                )
                return STATUS_NETWORK, ""
            time.sleep(NETWORK_PAUSE)
