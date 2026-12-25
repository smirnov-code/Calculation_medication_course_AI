"""Тесты понятных окон ошибок (gui\\errors.py): ключ, лимит, файл, сломанная сборка, прочее."""

from __future__ import annotations

from gui.errors import explain

# Тексты — как их печатает агент и мост (см. журналы релиза 24.12)
KEY_401 = "RuntimeError: Ключ proxyapi.ru не принят (401). Проверьте ключ на вкладке «Настройки»."
LIMIT_429 = "RuntimeError: Превышен лимит запросов proxyapi.ru (429): проверьте баланс и лимиты"
NO_KEY = "RuntimeError: Не задан PROXYAPI_KEY: проверь файл agent/.env"


def test_explain_shows_key_rejected_with_code():
    title, body = explain(KEY_401)
    assert title == "Ключ proxyapi.ru не принят"
    assert "(код 401)" in body
    assert "Настройки" in body


def test_explain_recognises_unauthorized_without_russian_text():
    title, _ = explain("HTTPStatusError: Unauthorized for url https://api.proxyapi.ru/v1 (403)")
    assert title == "Ключ proxyapi.ru не принят"


def test_explain_recognises_key_rejected_by_code_only():
    """Код 401/403 в тексте про proxyapi.ru — та же беда, даже если слов про ключ нет."""
    title, _ = explain("Ошибка запроса к proxyapi.ru (403): Forbidden")
    assert title == "Ключ proxyapi.ru не принят"


def test_explain_shows_rate_limit_with_advice():
    title, body = explain(LIMIT_429)
    assert title == "Превышен лимит запросов proxyapi.ru"
    assert "баланс" in body


def test_explain_recognises_rate_limit_by_code_only():
    title, _ = explain("Ошибка запроса к proxyapi.ru (429): Too Many Requests")
    assert title == "Превышен лимит запросов proxyapi.ru"


def test_explain_shows_missing_key():
    title, body = explain(NO_KEY)
    assert title == "Не задан ключ proxyapi.ru"
    assert "PROXYAPI_KEY" not in title
    assert "Настройки" in body


def test_explain_shows_missing_file_path():
    title, body = explain("FileNotFoundError: Файл не найден: C:\\data\\input.xlsx")
    assert title == "Файл не найден"
    assert "C:\\data\\input.xlsx" in body


def test_explain_shows_broken_install():
    title, body = explain("RuntimeError: Не удалось загрузить модули агента: нет модуля excel_processor")
    assert title == "Не удалось запустить расчёт"
    assert "нет модуля excel_processor" in body


def test_explain_unknown_error_keeps_raw_text_and_log_hint():
    title, body = explain("ValueError: что-то пошло не так")
    assert title == "Расчёт не выполнен"
    assert "ValueError: что-то пошло не так" in body
    assert "Открыть лог" in body
