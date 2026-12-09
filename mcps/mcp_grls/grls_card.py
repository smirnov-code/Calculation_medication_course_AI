"""Карточка препарата ГРЛС: идентификаторы и скачивание инструкции."""

from __future__ import annotations

import json
import logging
import re
import warnings
from pathlib import Path

import httpx
from bs4 import BeautifulSoup

from app_log import say
from grls_params import HEADERS
from grls_pause import wait
from settings import INSTRUCTIONS_DIR

# Адреса страниц сайта ГРЛС
BASE_URL = "https://grls.rosminzdrav.ru/"
CARD_URL = BASE_URL + "Grls_View_v2.aspx?routingGuid={guid}"
INSTR_METHOD = BASE_URL + "GRLS_View_V2.aspx/AddInstrImg"

# Скрытые поля карточки с идентификатором записи и номером РУ
ID_FIELD = "ctl00_plate_hfIdReg"
REG_FIELD = "ctl00_plate_RegNr"

# Символы, недопустимые в именах папок и файлов
BAD_CHARS = re.compile(r'[\\/:*?"<>|\s]+')

# Сайт использует сертификат российского УЦ: проверку отключаем осознанно
warnings.filterwarnings("ignore", message="Unverified HTTPS request")


def card_url(guid: str) -> str:
    """Ссылка на карточку препарата по его routingGuid.

    Args:
        guid: Идентификатор записи из таблицы результатов ГРЛС.

    Returns:
        Полный адрес карточки препарата.
    """
    return CARD_URL.format(guid=guid)


def _hidden(soup: BeautifulSoup, field_id: str) -> str:
    """Возвращает значение скрытого поля карточки по его id."""
    node = soup.find(id=field_id)
    return (node.get("value") or "").strip() if node else ""


def _safe(name: str, fallback: str) -> str:
    """Приводит строку к безопасному имени папки или файла."""
    cleaned = BAD_CHARS.sub("_", name).strip("_")
    return cleaned[:80] or fallback


def _instruction_file(
    client: httpx.Client,
    page: str,
    reg_number: str,
    id_reg: str,
) -> str:
    """Запрашивает у сайта список инструкций и берёт первый PDF.

    Сайт получает данные через веб-метод AddInstrImg: в ответ приходит JSON,
    внутри которого Sources[].Instructions[].Images[].Url — ссылки на файлы.

    Args:
        client: Клиент с cookies текущей сессии.
        page: Адрес карточки (нужен как Referer).
        reg_number: Номер регистрационного удостоверения.
        id_reg: Идентификатор записи из скрытого поля карточки.

    Returns:
        Относительный путь к PDF вида "\\InstrImg\\..." или пустая строка.
    """
    payload = json.dumps({"regNumber": reg_number, "idReg": id_reg}, ensure_ascii=False)
    response = client.post(
        INSTR_METHOD,
        content=payload.encode("utf-8"),
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "X-Requested-With": "XMLHttpRequest",
            "Referer": page,
        },
    )
    response.raise_for_status()
    inner = response.json().get("d") or "{}"
    data = json.loads(inner) if isinstance(inner, str) else inner
    for source in data.get("Sources") or []:
        for instruction in source.get("Instructions") or []:
            for image in instruction.get("Images") or []:
                url = str(image.get("Url") or "")
                if url.lower().endswith(".pdf"):
                    return url
    return ""


def _download(client: httpx.Client, relative: str, folder: Path, name: str) -> Path:
    """Скачивает PDF по относительному пути сайта в папку препарата."""
    url = BASE_URL + relative.replace("\\", "/").lstrip("/")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{name}.pdf"
    response = client.get(url)
    response.raise_for_status()
    target.write_bytes(response.content)
    return target


# Повторы при сбое сайта: 5xx и таймаут — до трёх попыток с паузой 30–60 с.
# Остальные ошибки (4xx, битый JSON) повтор не исправят — выходим сразу.
CARD_ATTEMPTS = 3
CARD_PAUSE_MIN = 30.0
CARD_PAUSE_MAX = 60.0


def _retryable(error: Exception) -> bool:
    """Проверяет, имеет ли смысл повторить запрос после этой ошибки.

    Повторяем только сбои сайта: ответ 5xx и таймаут.

    Args:
        error: Исключение, которым закончилась попытка.

    Returns:
        True, если запрос стоит повторить.
    """
    if isinstance(error, httpx.TimeoutException):
        return True
    if isinstance(error, httpx.HTTPStatusError):
        return error.response.status_code >= 500
    return False


def _reason(error: Exception) -> str:
    """Короткое описание сбоя для журнала: без многострочных хвостов httpx.

    Args:
        error: Исключение, которым закончилась попытка.

    Returns:
        Текст вида "HTTP 500", "таймаут (ReadTimeout)" или первая строка ошибки.
    """
    if isinstance(error, httpx.HTTPStatusError):
        return f"HTTP {error.response.status_code}"
    if isinstance(error, httpx.TimeoutException):
        return f"таймаут ({type(error).__name__})"
    text = str(error).strip()
    return text.splitlines()[0] if text else type(error).__name__


def _load_instruction(guid: str, drug_name: str, folder: Path) -> Path | None:
    """Одна попытка: открыть карточку препарата и скачать его инструкцию.

    Args:
        guid: Идентификатор записи ГРЛС (routingGuid).
        drug_name: Название препарата — для имени папки с инструкциями.
        folder: Папка, куда сохраняется PDF.

    Returns:
        Путь к скачанному PDF или None, если инструкции на сайте нет.

    Raises:
        Exception: Любой сбой запроса к сайту (5xx, таймаут, обрыв, битый ответ).
    """
    page = card_url(guid)
    with httpx.Client(
        timeout=90,
        follow_redirects=True,
        headers=HEADERS,
        verify=False,
    ) as client:
        answer = client.get(page)
        answer.raise_for_status()
        soup = BeautifulSoup(answer.text, "html.parser")
        id_reg = _hidden(soup, ID_FIELD)
        reg_number = _hidden(soup, REG_FIELD)
        say(f"[карточка] {drug_name}: idReg={id_reg}, номер РУ={reg_number}")
        relative = _instruction_file(client, page, reg_number, id_reg)
        if not relative:
            say(f"[карточка] {drug_name}: инструкция не найдена", logging.WARNING)
            return None
        # все инструкции лежат одной кучей: имя = препарат + номер РУ
        name = f"{_safe(drug_name, guid)}_{_safe(reg_number, guid)}"
        return _download(client, relative, folder, name)


# Кэш на время одного прогона: guid записи ГРЛС -> (ссылка, путь к PDF).
# Одинаковая запись реестра даёт одну инструкцию, поэтому повторно не качаем.
_CACHE: dict[str, tuple[str, Path | None]] = {}


def fetch_instruction(guid: str, drug_name: str) -> tuple[str, Path | None]:
    """Открывает карточку препарата и скачивает его инструкцию.

    Сайт периодически отвечает 500 на запрос инструкции (AddInstrImg) или не
    укладывается в таймаут. Такие сбои повторяются: до трёх попыток с паузой
    30–60 с, номер попытки и итог пишутся в журнал. Ошибки 4xx и битый ответ
    не повторяются — повтор их не исправит. Отсутствие инструкции на карточке —
    не сбой, повтор не делается.

    Результат запоминается по routingGuid на время прогона: если препарат
    встречается в таблице несколько раз (например, разные объёмы упаковки),
    карточка и PDF повторно не запрашиваются.

    Args:
        guid: Идентификатор записи ГРЛС (routingGuid).
        drug_name: Название препарата — для имени папки с инструкциями.

    Returns:
        Пару (ссылка на карточку, путь к скачанному PDF или None).
    """
    if guid in _CACHE:
        say(f"[карточка] {drug_name}: эта запись уже обработана в текущем прогоне")
        return _CACHE[guid]

    page = card_url(guid)
    if not guid:
        say(f"[карточка] {drug_name}: нет ссылки на карточку", logging.WARNING)
        return page, None

    target: Path | None = None
    attempt = 0
    for attempt in range(1, CARD_ATTEMPTS + 1):
        try:
            target = _load_instruction(guid, drug_name, INSTRUCTIONS_DIR)
            break
        except Exception as error:  # сбой карточки не должен ломать прогон
            reason = _reason(error)
            if _retryable(error) and attempt < CARD_ATTEMPTS:
                say(
                    f"[карточка] {drug_name}: сбой сайта — {reason} "
                    f"(попытка {attempt}/{CARD_ATTEMPTS}), пробуем ещё раз",
                    logging.WARNING,
                )
                wait(CARD_PAUSE_MIN, CARD_PAUSE_MAX, "повтор после сбоя ГРЛС")
                continue
            say(
                f"[карточка] {drug_name}: ошибка — {reason} "
                f"(попытка {attempt}/{CARD_ATTEMPTS}), инструкции нет",
                logging.WARNING,
            )
            return page, None

    _CACHE[guid] = (page, target)
    if target is None:
        return page, None
    say(
        f"[карточка] {drug_name}: инструкция сохранена "
        f"(попытка {attempt}/{CARD_ATTEMPTS}) — {target}"
    )
    return page, target
