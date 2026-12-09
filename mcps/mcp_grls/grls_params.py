"""Параметры поиска и поля формы для сайта ГРЛС."""

from __future__ import annotations

import random
import re
import string
import uuid

# Адреса и заголовки — как у обычного браузера
SEARCH_URL = "https://grls.rosminzdrav.ru/GRLS.aspx"
HOME_URL = "https://grls.rosminzdrav.ru/"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
}


def build_params(drug_name: str) -> dict[str, str]:
    """Собирает параметры поиска по торговому наименованию.

    Набор повторяет адресную строку ГРЛС после успешного поиска:
    лекарственные препараты (isfs=0), два состояния (regtype=1,6),
    сортировка по дате регистрации, одноразовый token.

    Args:
        drug_name: Название препарата для поиска.

    Returns:
        Словарь GET-параметров для страницы GRLS.aspx.
    """
    return {
        "RegNumber": "",
        "MnnR": "",
        "lf": "",
        "TradeNmR": drug_name,
        "OwnerName": "",
        "MnfOrg": "",
        "MnfOrgCountry": "",
        "isfs": "0",
        "regtype": "1,6",
        "pageSize": "50",
        "token": str(uuid.uuid4()),
        "order": "Registered",
        "orderType": "desc",
        "pageNum": "1",
    }


def form_field(html: str, name: str) -> str:
    """Достаёт value поля формы по его имени (нужно для POST).

    Args:
        html: HTML страницы с формой поиска.
        name: Имя поля, например "__VIEWSTATE".

    Returns:
        Значение поля или пустая строка, если поле не найдено.
    """
    tag = re.search(r'(?is)<input[^>]*name="%s"[^>]*>' % re.escape(name), html)
    if not tag:
        return ""
    value = re.search(r'value="([^"]*)"', tag.group(0))
    return value.group(1) if value else ""


def captcha_code() -> str:
    """Генерирует код капчи.

    Капча на сайте проверяется только в браузере (jquery-captcha),
    сервер код не сверяет, поэтому подходит любая непустая строка.
    """
    alphabet = string.ascii_uppercase + string.digits
    return "".join(random.choice(alphabet) for _ in range(4))
