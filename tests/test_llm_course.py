"""Тесты расчёта курса (agent\\llm_course.py): JSON-ответ, пересчёт ceil и кэш.

Сеть и ключ не нужны: httpx.Client подменяется фальшивым клиентом, который
отдаёт заготовленные ответы, а PDF и выбор раздела — заглушками.
"""

from __future__ import annotations

import json

import httpx
import pytest

import llm_course

CHAT_URL_SUFFIX = "/chat/completions"

# Текст «инструкции» для выбора раздела: два заголовка, строки с точкой не считаются
SECTION_TEXT = (
    "Способ применения и дозы\n"
    "По 1 таблетке 1 раз в день.\n"
    "Побочное действие\n"
    "Тошнота.\n"
)
DOSE_SECTION = "Способ применения и дозы\nПо 1 таблетке 1 раз в день."


class FakeResponse:
    """Ответ proxyapi.ru: 200 с телом JSON либо ошибка с кодом."""

    def __init__(self, payload: dict | None = None, status_code: int = 200):
        self.payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        """Повторяет поведение httpx: на коде 4xx/5xx бросает HTTPStatusError."""
        if self.status_code >= 400:
            request = httpx.Request("POST", f"https://api.proxyapi.ru/v1{CHAT_URL_SUFFIX}")
            raise httpx.HTTPStatusError(f"HTTP {self.status_code}", request=request, response=self)

    def json(self) -> dict:
        """Возвращает заготовленное тело ответа."""
        return self.payload


def chat_answer(content: str) -> FakeResponse:
    """Оборачивает строку ответа модели в структуру ответа OpenAI-совместимого API."""
    return FakeResponse({"choices": [{"message": {"content": content}}]})


def fake_network(monkeypatch, *responses):
    """Подменяет httpx.Client в llm_course и возвращает список ушедших запросов.

    Ответы выдаются по очереди, последний повторяется — так проверяются повторы.
    """
    sent: list[dict] = []
    queue = list(responses)

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc_info):
            return False

        def post(self, url, json=None, headers=None):
            sent.append({"url": url, "json": json, "headers": headers})
            item = queue.pop(0) if len(queue) > 1 else queue[0]
            if isinstance(item, Exception):
                raise item
            return item

    monkeypatch.setattr(llm_course.httpx, "Client", FakeClient)
    return sent


@pytest.fixture(autouse=True)
def test_key(monkeypatch):
    """Ключ задаётся тестом: ни окружение, ни agent\\.env на прогон не влияют."""
    monkeypatch.setattr(llm_course, "API_KEY", "test-key")


@pytest.fixture(autouse=True)
def clear_cache(monkeypatch):
    """Кэш разделов и курсов — свой на каждый тест."""
    monkeypatch.setattr(llm_course, "_sections", {})
    monkeypatch.setattr(llm_course, "_courses", {})


def test_ask_json_parses_plain_json_and_sends_expected_request(monkeypatch):
    sent = fake_network(monkeypatch, chat_answer('{"found": true, "start": 1, "end": -1}'))
    answer = llm_course.ask_json("система", "данные", "раздел")
    assert answer == {"found": True, "start": 1, "end": -1}
    assert sent[0]["url"].endswith(CHAT_URL_SUFFIX)
    assert sent[0]["headers"]["Authorization"] == "Bearer test-key"
    assert sent[0]["json"]["temperature"] == 0
    assert sent[0]["json"]["response_format"] == {"type": "json_object"}


def test_ask_json_extracts_json_from_noisy_text(monkeypatch):
    content = 'Вот ответ: {"pack_units": 30, "daily_units": 1} — готово'
    fake_network(monkeypatch, chat_answer(content))
    assert llm_course.ask_json("система", "данные", "курс") == {"pack_units": 30, "daily_units": 1}


def test_ask_json_rejects_json_that_is_not_an_object(monkeypatch):
    fake_network(monkeypatch, chat_answer("[1, 2, 3]"))
    with pytest.raises(RuntimeError, match="Ожидался JSON-объект"):
        llm_course.ask_json("система", "данные", "курс")


def test_ask_json_rejects_text_without_json(monkeypatch):
    fake_network(monkeypatch, chat_answer("не могу ответить"))
    with pytest.raises(RuntimeError, match="Модель вернула не JSON"):
        llm_course.ask_json("система", "данные", "курс")


def test_ask_json_without_key_does_not_touch_the_network(monkeypatch):
    monkeypatch.setattr(llm_course, "API_KEY", "")
    sent = fake_network(monkeypatch, chat_answer("{}"))
    with pytest.raises(RuntimeError, match="PROXYAPI_KEY"):
        llm_course.ask_json("система", "данные", "раздел")
    assert sent == []


def test_key_rejected_is_not_retried(monkeypatch):
    sent = fake_network(monkeypatch, FakeResponse(status_code=401))
    with pytest.raises(RuntimeError, match=r"Ключ proxyapi\.ru не принят \(401\)"):
        llm_course.ask_json("система", "данные", "раздел")
    assert len(sent) == 1


def test_rate_limit_is_retried_and_then_reported(monkeypatch):
    sleeps: list[float] = []
    monkeypatch.setattr(llm_course.time, "sleep", lambda seconds: sleeps.append(seconds))
    sent = fake_network(monkeypatch, FakeResponse(status_code=429))
    with pytest.raises(RuntimeError, match=r"Превышен лимит запросов proxyapi\.ru \(429\)"):
        llm_course.ask_json("система", "данные", "курс")
    assert len(sent) == llm_course.RATE_LIMIT_ATTEMPTS
    assert sleeps == [llm_course.RATE_LIMIT_PAUSE] * (llm_course.RATE_LIMIT_ATTEMPTS - 1)


def test_rate_limit_then_success(monkeypatch):
    sleeps: list[float] = []
    monkeypatch.setattr(llm_course.time, "sleep", lambda seconds: sleeps.append(seconds))
    sent = fake_network(monkeypatch, FakeResponse(status_code=429), chat_answer('{"found": false}'))
    assert llm_course.ask_json("система", "данные", "раздел") == {"found": False}
    assert len(sent) == 2
    assert sleeps == [llm_course.RATE_LIMIT_PAUSE]


def test_other_http_error_is_reported_with_code(monkeypatch):
    fake_network(monkeypatch, FakeResponse(status_code=500))
    with pytest.raises(RuntimeError, match=r"Ошибка запроса к proxyapi\.ru \(500\)"):
        llm_course.ask_json("система", "данные", "курс")


def course_answer(**fields) -> FakeResponse:
    """Ответ модели по расчёту курса: JSON-строка внутри ответа API."""
    answer = {
        "drug": "Аевит",
        "dose_text": "по 1 таблетке в день",
        "max_single_dose": "1 таблетка",
        "max_daily_dose": "1 таблетка",
        "daily_units": 1,
        "unit": "таблетки",
        "pack_units": 30,
        "course_days_min": 30,
        "calculation": "30 / 1 = 30",
    }
    answer.update(fields)
    return chat_answer(json.dumps(answer, ensure_ascii=False))


def test_calculate_course_keeps_model_answer_when_arithmetic_matches(monkeypatch):
    fake_network(monkeypatch, course_answer())
    answer = llm_course.calculate_course("Аевит таб. №30", "по 1 таблетке в день")
    assert answer["course_days_min"] == 30


def test_calculate_course_recalculates_wrong_number_of_days(monkeypatch):
    fake_network(monkeypatch, course_answer(course_days_min=31))
    answer = llm_course.calculate_course("Аевит таб. №30", "по 1 таблетке в день")
    assert answer["course_days_min"] == 30


def test_calculate_course_rounds_up_fractional_daily_dose(monkeypatch):
    """30 таблеток по 0,4 в сутки — 75 дней; неверные 70 дней модель пересчитываются."""
    fake_network(monkeypatch, course_answer(daily_units=0.4, course_days_min=70))
    answer = llm_course.calculate_course("Аевит таб. №30", "по 0,4 таблетки в сутки")
    assert answer["course_days_min"] == 75


def test_calculate_course_ignores_division_noise(monkeypatch):
    """1/7 в сутки: 10 / 0,142857 = 70,00007 — округление до тысячных даёт ровно 70, а не 71."""
    fake_network(monkeypatch, course_answer(daily_units=0.142857, pack_units=10, course_days_min=71))
    answer = llm_course.calculate_course("Препарат таб. №10", "5 таблеток 1 раз в неделю")
    assert answer["course_days_min"] == 70


def test_calculate_course_keeps_zero_when_data_is_missing(monkeypatch):
    fake_network(monkeypatch, course_answer(daily_units=0, pack_units=0, course_days_min=0))
    answer = llm_course.calculate_course("Препарат без дозировки", "нет данных")
    assert answer["course_days_min"] == 0


def test_choose_section_takes_range_from_model(monkeypatch):
    fake_network(monkeypatch, chat_answer('{"found": true, "start": 0, "end": 1}'))
    headings = llm_course.find_headings(SECTION_TEXT)
    assert llm_course.choose_section(SECTION_TEXT, headings) == DOSE_SECTION


def test_choose_section_falls_back_to_keywords_when_model_found_nothing(monkeypatch):
    fake_network(monkeypatch, chat_answer('{"found": false, "start": -1, "end": -1}'))
    headings = llm_course.find_headings(SECTION_TEXT)
    assert llm_course.choose_section(SECTION_TEXT, headings) == DOSE_SECTION


def test_course_for_pdf_caches_section_and_course(monkeypatch, tmp_path):
    """Один PDF — один выбор раздела; курс считается на пару «PDF + упаковка»."""
    pdf = tmp_path / "Аевит_ЛП.pdf"
    calls = {"extract": 0, "choose": 0, "calculate": 0}

    def fake_extract(path):
        calls["extract"] += 1
        return SECTION_TEXT

    def fake_choose(text, headings):
        calls["choose"] += 1
        return DOSE_SECTION

    def fake_calculate(pack, section):
        calls["calculate"] += 1
        return {"course_days_min": 30}

    monkeypatch.setattr(llm_course, "extract_text", fake_extract)
    monkeypatch.setattr(llm_course, "choose_section", fake_choose)
    monkeypatch.setattr(llm_course, "calculate_course", fake_calculate)

    first = llm_course.course_for_pdf(pdf, "Аевит таб. №30")
    second = llm_course.course_for_pdf(pdf, "Аевит таб. №30")
    assert first["section"] == DOSE_SECTION
    assert second is first
    assert calls == {"extract": 1, "choose": 1, "calculate": 1}

    third = llm_course.course_for_pdf(pdf, "Аевит таб. №60")
    assert calls == {"extract": 1, "choose": 1, "calculate": 2}
    assert third["section"] == first["section"]
    assert third is not first


def test_section_cache_is_kept_per_pdf_file(monkeypatch, tmp_path):
    seen: list[str] = []

    def fake_extract(path):
        seen.append(path.name)
        return SECTION_TEXT

    monkeypatch.setattr(llm_course, "extract_text", fake_extract)
    monkeypatch.setattr(llm_course, "choose_section", lambda text, headings: DOSE_SECTION)
    monkeypatch.setattr(llm_course, "calculate_course", lambda pack, section: {"course_days_min": 30})

    for name in ("Аевит.pdf", "Агалатес.pdf"):
        llm_course.course_for_pdf(tmp_path / name, "упаковка")
    assert seen == ["Аевит.pdf", "Агалатес.pdf"]
