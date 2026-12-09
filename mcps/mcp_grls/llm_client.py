"""Клиент proxyapi.ru: строгий JSON-ответ, temperature=0, повторы при сбоях."""

from __future__ import annotations

import json
import time

import httpx

from settings import (
    LLM_ATTEMPTS,
    LLM_BASE_URL,
    LLM_MODEL,
    LLM_PAUSE,
    LLM_TIMEOUT,
    PROXYAPI_KEY,
)

# Схема ответа по умолчанию: единственное поле — извлечённое название
RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {"name": {"type": "string"}},
    "required": ["name"],
    "additionalProperties": False,
}


class LLMError(RuntimeError):
    """Ошибка обращения к языковой модели."""


def _payload(
    system_prompt: str,
    user_prompt: str,
    schema: dict,
    schema_name: str,
) -> dict:
    """Собирает тело запроса с жёсткой схемой ответа (без max_tokens).

    Args:
        system_prompt: Системная инструкция с правилами и примерами.
        user_prompt: Данные для разбора.
        schema: JSON-схема ожидаемого ответа модели.
        schema_name: Имя схемы для сервера (произвольное).

    Returns:
        Словарь — тело POST-запроса к chat/completions.
    """
    return {
        "model": LLM_MODEL,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": schema_name,
                "strict": True,
                "schema": schema,
            },
        },
    }


# При 429 (лимит запросов) повторяем не больше 3 раз с длинной паузой;
# 401/403 — ключ не принят, повторять бессмысленно
RATE_LIMIT_ATTEMPTS = 3
RATE_LIMIT_PAUSE = 30.0
KEY_ERROR_CODES = (401, 403)


def ask_json(
    system_prompt: str,
    user_prompt: str,
    schema: dict | None = None,
    schema_name: str = "drug_name",
) -> dict:
    """Отправляет запрос к модели и возвращает разобранный JSON-ответ.

    Args:
        system_prompt: Системная инструкция с правилами и примерами.
        user_prompt: Строка, которую нужно разобрать.
        schema: JSON-схема ответа; по умолчанию схема с полем "name".
        schema_name: Имя схемы для сервера.

    Returns:
        Словарь с полями, описанными в схеме.

    Raises:
        LLMError: Если ключ не задан или не принят (401/403), исчерпан лимит
            запросов (429) или модель не ответила за все попытки.
    """
    if not PROXYAPI_KEY:
        raise LLMError("Не задан PROXYAPI_KEY: впиши ключ в файл .env")

    url = f"{LLM_BASE_URL}/chat/completions"
    headers = {"Authorization": f"Bearer {PROXYAPI_KEY}"}
    body = _payload(system_prompt, user_prompt, schema or RESPONSE_SCHEMA, schema_name)
    last_error = "нет попыток"
    rate_attempts = 0

    for attempt in range(1, LLM_ATTEMPTS + 1):
        try:
            with httpx.Client(timeout=LLM_TIMEOUT) as client:
                response = client.post(url, json=body, headers=headers)
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
            data = json.loads(content)
            if not isinstance(data, dict):
                raise ValueError(f"ожидался JSON-объект, получено: {type(data).__name__}")
            return data
        except httpx.HTTPStatusError as error:
            code = error.response.status_code
            # Ключ не принят: повторять бессмысленно, сообщаем сразу
            if code in KEY_ERROR_CODES:
                raise LLMError(
                    f"Ключ proxyapi.ru не принят ({code}). "
                    "Проверьте ключ на вкладке «Настройки»."
                ) from error
            # Лимит запросов: не больше RATE_LIMIT_ATTEMPTS попыток с длинной паузой
            if code == 429:
                rate_attempts += 1
                if rate_attempts >= RATE_LIMIT_ATTEMPTS or attempt >= LLM_ATTEMPTS:
                    raise LLMError(
                        f"Превышен лимит запросов proxyapi.ru ({code}): "
                        "проверьте баланс и лимиты"
                    ) from error
                last_error = f"{type(error).__name__}: {error}"
                time.sleep(RATE_LIMIT_PAUSE)
                continue
            last_error = f"{type(error).__name__}: {error}"
        except Exception as error:  # любой сбой повторяем, а не роняем сервер
            last_error = f"{type(error).__name__}: {error}"
        if attempt < LLM_ATTEMPTS:
            time.sleep(LLM_PAUSE)

    raise LLMError(
        f"Модель не ответила за {LLM_ATTEMPTS} попыток. Последняя ошибка: {last_error}"
    )
