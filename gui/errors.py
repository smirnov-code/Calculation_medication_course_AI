"""Понятные окна для ошибок расчёта: что случилось и что делать.

Агент сообщает об ошибке маркером `@@ERROR@@ <текст>`, окно получает её
событием `error` (gui/runner.py → gui/app.py). Технический текст вроде
`RuntimeError: ...` пользователю мало что говорит, поэтому здесь он
переводится в короткое объяснение на человеческом языке.
"""

from __future__ import annotations

import re

# Код ошибки proxyapi.ru в скобках: «... (401)», «... (429)»
_CODE = re.compile(r"\((\d{3})\)")
# Путь из текста «Файл не найден: <путь>»
_FILE = re.compile(r"Файл не найден:\s*(.+)$", re.MULTILINE)


def _code(text: str) -> str:
    """Возвращает код из текста ошибки или пустую строку.

    Args:
        text: Текст ошибки агента.

    Returns:
        Код из скобок (например, "401") либо "".
    """
    match = _CODE.search(text)
    return match.group(1) if match else ""


def explain(text: str) -> tuple[str, str]:
    """Переводит текст ошибки агента в заголовок и пояснение для окна.

    Args:
        text: Текст после маркера `@@ERROR@@`, например
            «RuntimeError: Ключ proxyapi.ru не принят (401). …».

    Returns:
        Пару (заголовок окна, текст окна): что случилось и что делать.
    """
    low = text.lower()
    if "ключ proxyapi.ru не принят" in low or "unauthorized" in low:
        return _key_rejected(text)
    if "превышен лимит запросов" in low or "too many requests" in low:
        return _rate_limited()
    if "proxyapi_key" in low:
        return _key_missing()
    # Страховка: код 401/403/429 в тексте про proxyapi.ru — та же беда
    code = _code(text)
    if "proxyapi.ru" in low and code in ("401", "403"):
        return _key_rejected(text)
    if "proxyapi.ru" in low and code == "429":
        return _rate_limited()
    if "файл не найден" in low:
        return _file_missing(text)
    if "не удалось загрузить модули агента" in low:
        return _broken_install(text)
    return _unknown(text)


def _key_rejected(text: str) -> tuple[str, str]:
    """Окно для 401/403: ключ не принят — что проверить и где."""
    code = _code(text)
    note = f" (код {code})" if code else ""
    return (
        "Ключ proxyapi.ru не принят",
        f"Сервис proxyapi.ru отклонил ключ доступа{note}: ключ устарел, "
        "удалён или скопирован с ошибкой.\n\n"
        "Что делать:\n"
        "1. Откройте вкладку «Настройки».\n"
        "2. Вставьте ключ заново — скопируйте его в личном кабинете proxyapi.ru.\n"
        "3. Нажмите «Сохранить» и запустите расчёт снова.\n\n"
        "Расчёт остановлен.",
    )


def _rate_limited() -> tuple[str, str]:
    """Окно для 429: исчерпан лимит запросов или баланс."""
    return (
        "Превышен лимит запросов proxyapi.ru",
        "Сервис proxyapi.ru временно не принимает запросы: закончился лимит "
        "запросов или деньги на балансе.\n\n"
        "Что делать:\n"
        "1. Проверьте баланс и лимиты в личном кабинете proxyapi.ru.\n"
        "2. Через несколько минут запустите расчёт снова.\n\n"
        "Расчёт остановлен.",
    )


def _key_missing() -> tuple[str, str]:
    """Окно для случая, когда ключ proxyapi.ru вообще не задан."""
    return (
        "Не задан ключ proxyapi.ru",
        "Программа не нашла ключ доступа к proxyapi.ru.\n\n"
        "Что делать:\n"
        "1. Откройте вкладку «Настройки».\n"
        "2. Вставьте ключ proxyapi.ru и нажмите «Сохранить».\n"
        "3. Запустите расчёт снова.",
    )


def _file_missing(text: str) -> tuple[str, str]:
    """Окно для пропавшего Excel-файла: путь и что делать."""
    match = _FILE.search(text)
    path = match.group(1).strip() if match else ""
    where = f":\n{path}" if path else "."
    return (
        "Файл не найден",
        f"Excel-файл, выбранный для расчёта, не найден{where}\n\n"
        "Что делать: проверьте, что файл не переименован и не удалён, "
        "затем выберите его снова.",
    )


def _broken_install(text: str) -> tuple[str, str]:
    """Окно для сломанного окружения агента: модули не загрузились."""
    return (
        "Не удалось запустить расчёт",
        "Не загрузились части программы, которые считают курс: папка "
        "программы повреждена или скопирована не полностью.\n\n"
        "Что делать: распакуйте программу из архива заново и повторите расчёт.\n\n"
        f"Подробности: {text}",
    )


def _unknown(text: str) -> tuple[str, str]:
    """Окно для всех остальных ошибок: сырой текст и подсказка про лог."""
    return (
        "Расчёт не выполнен",
        f"Во время расчёта произошла ошибка:\n{text}\n\n"
        "Что делать: нажмите «Открыть лог» — там подробности для разработчика.",
    )
