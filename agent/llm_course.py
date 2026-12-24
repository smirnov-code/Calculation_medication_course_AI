"""Расчёт курса по инструкции через LLM: раздел о дозах, токены и кэш."""

from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

from agent_log import AGENT_HOME, get_logger
from pdf_text import extract_text, find_headings, keyword_section, section_by_headings

# Ключ читается из <CRM_HOME>\agent\.env, если задан CRM_HOME,
# иначе из .env рядом с модулем (запуск из исходников)
load_dotenv(AGENT_HOME / ".env")

API_KEY = os.getenv("PROXYAPI_KEY", "").strip()
BASE_URL = os.getenv("LLM_BASE_URL", "https://api.proxyapi.ru/openai/v1").strip().rstrip("/")
MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini").strip()
TIMEOUT = 180.0
# При 429 (лимит запросов) — не больше 3 попыток с паузой 30 с;
# 401/403 — ключ не принят, повторять бессмысленно
RATE_LIMIT_ATTEMPTS = 3
RATE_LIMIT_PAUSE = 30.0
KEY_ERROR_CODES = (401, 403)

logger = get_logger("agent.course")

# Кэш: раздел о дозах — по имени PDF, расчёт курса — по паре (PDF, упаковка).
# Один и тот же файл инструкции не заставляет платить за заголовки повторно.
_sections: dict[str, str] = {}
_courses: dict[tuple[str, str], dict] = {}

# Промпт выбора раздела: модели дают только заголовки, без текста инструкции
HEADINGS_PROMPT = """Ты разбираешь структуру инструкции к лекарственному препарату.
Тебе дают нумерованный список строк, похожих на заголовки разделов PDF, в порядке появления.
Найди раздел, где описаны дозировка и способ приёма: сколько и как часто принимать.

Подсказки:
- раздел может называться «Способ применения и дозы», «Режим дозирования»,
  «Рекомендуемая доза», «Путь и (или) способ введения»;
- если доза и продолжительность курса стоят в разных разделах, начало бери по первому
  из них, а конец — по заголовку, который идёт после раздела о продолжительности;
- не выбирай только «Путь и (или) способ введения», если доза указана отдельно;
- у одного препарата бывает несколько форм выпуска с разными дозами: нужен раздел,
  где перечислены все варианты.

Ответ строго в JSON без пояснений:
{"found": true, "start": <номер первого заголовка раздела>, "end": <номер следующего раздела или -1>}
Если подходящего раздела нет: {"found": false, "start": -1, "end": -1}."""

# Промпт расчёта: только фрагмент про дозы и строка упаковки из чека
COURSE_PROMPT = """Ты фармацевт. По фрагменту инструкции определи максимальную обычную дозировку
и посчитай, за сколько дней закончится упаковка.

Правила:
- бери обычный режим приёма для взрослых и выбирай схему с максимальной СУТОЧНОЙ дозой,
  а не с максимальной разовой;
- пропускай ударные (насыщающие) дозы, разовые приёмы перед процедурами и схемы
  «по назначению врача» без конкретных цифр;
- если указан диапазон («1-2 капсулы 1-2 раза в день»), бери верхнюю границу;
- единицы пиши те же, что в упаковке (капсулы, таблетки), не заменяй капсулы на капли;
- если доза задана на неделю или месяц, пересчитай её в суточную:
  5 капсул 1 раз в неделю — это 5/7 капсулы в сутки;
- max_single_dose — максимальная разовая доза, max_daily_dose — максимальная суточная
  доза (для недельной схемы её суточный эквивалент);
- daily_units — сколько единиц препарата (капсул, таблеток, мл) принимается за сутки
  при такой дозе, число может быть дробным;
- pack_units — количество единиц в упаковке: №30 — это 30 капсул;
- course_days_min — минимальное целое число дней, за которое упаковка израсходуется:
  округление вверх от pack_units / daily_units;
- если данных не хватает, поставь 0 и объясни причину в поле calculation.

Ответ строго в JSON без пояснений:
{"drug": "...", "dose_text": "...", "max_single_dose": "...", "max_daily_dose": "...",
 "daily_units": 0, "unit": "...", "pack_units": 0, "course_days_min": 0,
 "calculation": "..."}"""


def ask_json(system_prompt: str, user_prompt: str, tag: str) -> dict:
    """Отправляет запрос к LLM и возвращает разобранный JSON-ответ.

    Расход токенов пишется в лог: по нему видно, сколько стоил каждый шаг.

    Args:
        system_prompt: Системная инструкция с правилами и форматом ответа.
        user_prompt: Данные для разбора (заголовки или фрагмент инструкции).
        tag: Метка шага для логов.

    Returns:
        Словарь с ответом модели.

    Raises:
        RuntimeError: Если ключ не задан или не принят (401/403), исчерпан лимит
            запросов (429) или ответ не является JSON-объектом.
    """
    if not API_KEY:
        raise RuntimeError("Не задан PROXYAPI_KEY: проверь файл agent/.env")

    body = {
        "model": MODEL,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "response_format": {"type": "json_object"},
    }
    headers = {"Authorization": f"Bearer {API_KEY}"}
    url = f"{BASE_URL}/chat/completions"

    data: dict = {}
    for attempt in range(1, RATE_LIMIT_ATTEMPTS + 1):
        try:
            with httpx.Client(timeout=TIMEOUT) as client:
                response = client.post(url, json=body, headers=headers)
            response.raise_for_status()
            data = response.json()
            break
        except httpx.HTTPStatusError as error:
            code = error.response.status_code
            # Ключ не принят: повторять бессмысленно, сообщаем сразу
            if code in KEY_ERROR_CODES:
                logger.error("[%s] Ключ proxyapi.ru не принят (%s)", tag, code)
                raise RuntimeError(
                    f"Ключ proxyapi.ru не принят ({code}). "
                    "Проверьте ключ на вкладке «Настройки»."
                ) from error
            # Лимит запросов: до RATE_LIMIT_ATTEMPTS попыток с паузой 30 с
            if code == 429 and attempt < RATE_LIMIT_ATTEMPTS:
                logger.warning(
                    "[%s] Лимит запросов proxyapi.ru (429): попытка %s из %s, пауза %.0f с",
                    tag, attempt, RATE_LIMIT_ATTEMPTS, RATE_LIMIT_PAUSE,
                )
                time.sleep(RATE_LIMIT_PAUSE)
                continue
            if code == 429:
                raise RuntimeError(
                    f"Превышен лимит запросов proxyapi.ru ({code}): "
                    "проверьте баланс и лимиты"
                ) from error
            raise RuntimeError(f"Ошибка запроса к proxyapi.ru ({code}): {error}") from error

    content = data["choices"][0]["message"]["content"]
    logger.info("[%s] ответ модели получен", tag)

    try:
        parsed = json.loads(content)
    except json.JSONDecodeError:
        start, stop = content.find("{"), content.rfind("}")
        if start == -1 or stop <= start:
            raise RuntimeError(f"Модель вернула не JSON: {content[:200]}")
        parsed = json.loads(content[start : stop + 1])
    if not isinstance(parsed, dict):
        raise RuntimeError(f"Ожидался JSON-объект, получено: {type(parsed).__name__}")
    return parsed


def choose_section(text: str, headings: list[dict]) -> str:
    """Определяет границы раздела о дозах через LLM и вырезает его.

    Если модель не нашла раздел, используется резервный поиск по ключевым
    словам, а при его неудаче возвращается вся инструкция целиком.

    Args:
        text: Полный текст инструкции.
        headings: Список вероятных заголовков с позициями.

    Returns:
        Текст раздела о дозах или вся инструкция.
    """
    listing = "\n".join(
        f"{index}. {item['title']}" + ("  (возможно, о дозах)" if item["hint"] else "")
        for index, item in enumerate(headings)
    )
    answer = ask_json(HEADINGS_PROMPT, f"Заголовки PDF:\n{listing}", "раздел")

    start = int(answer.get("start", -1) or -1)
    end = int(answer.get("end", -1) or -1)
    if answer.get("found") and start >= 0:
        section = section_by_headings(text, headings, start, end)
        if section:
            logger.info(
                "Раздел выбран моделью: %s..%s («%s»), символов: %s",
                start,
                end,
                headings[start]["title"],
                len(section),
            )
            return section

    section = keyword_section(text)
    logger.warning("Модель не нашла раздел, запасной поиск: символов %s", len(section))
    return section


def calculate_course(pack: str, section: str) -> dict:
    """Считает минимальный обычный курс по фрагменту инструкции.

    Арифметику проверяем сами: если модель посчитала дни неверно, берём
    округление вверх от pack_units / daily_units.

    Args:
        pack: Строка упаковки из чека (название, дозировка, количество).
        section: Фрагмент инструкции про дозирование.

    Returns:
        Ответ модели: дозы, количество единиц и минимальный курс в днях.
    """
    user_prompt = f"Упаковка из чека: {pack}\n\nФрагмент инструкции:\n{section}"
    answer = ask_json(COURSE_PROMPT, user_prompt, "курс")

    pack_units = int(answer.get("pack_units") or 0)
    daily_units = float(answer.get("daily_units") or 0)
    # Округляем отношение до тысячных: модель пишет 1/7 как 0,142857, и деление
    # даёт 70.00007 — без этого ceil превращал ровно 70 дней в 71
    expected = math.ceil(round(pack_units / daily_units, 3)) if pack_units and daily_units else 0

    days = int(answer.get("course_days_min") or 0)
    if expected and days != expected:
        logger.warning(
            "Модель дала %s дней, по арифметике выходит %s — берём арифметику", days, expected
        )
        answer["course_days_min"] = expected
    return answer


def course_for_pdf(pdf_path: Path, pack: str) -> dict:
    """Считает минимальный обычный курс по PDF-инструкции с кэшем.

    Раздел о дозах запрашивается у модели один раз на файл инструкции, расчёт
    курса — один раз на пару «файл + упаковка». Повторные строки с той же
    инструкцией и упаковкой берут готовый ответ из кэша и денег не стоят.

    Args:
        pdf_path: Путь к скачанной инструкции.
        pack: Строка упаковки из чека (название, дозировка, количество).

    Returns:
        Ответ модели плюс ключ "section" с текстом, который ушёл в LLM.
    """
    name = pdf_path.name
    section = _sections.get(name)
    if section is None:
        text = extract_text(pdf_path)
        headings = find_headings(text)
        logger.info("Инструкция %s: символов %s, заголовков %s", name, len(text), len(headings))
        section = choose_section(text, headings)
        _sections[name] = section

    cached = _courses.get((name, pack))
    if cached is not None:
        logger.info("Курс для «%s» уже посчитан, беру из кэша", pack)
        return cached

    answer = calculate_course(pack, section)
    answer["section"] = section
    logger.info(
        "Ответ по «%s»: %s; в сутки %s %s; в упаковке %s; расчёт: %s",
        pack,
        answer.get("max_daily_dose", ""),
        answer.get("daily_units", "?"),
        answer.get("unit", ""),
        answer.get("pack_units", "?"),
        answer.get("calculation", ""),
    )
    _courses[(name, pack)] = answer
    return answer
