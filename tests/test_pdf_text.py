"""Тесты разбора текста инструкции (agent\\pdf_text.py): заголовки, разделы, вырезка."""

from __future__ import annotations

import pdf_text

# Небольшая «инструкция»: два раздела и обычные строки текста между ними
TEXT = (
    "ИНСТРУКЦИЯ\n"
    "Способ применения и дозы\n"
    "Внутрь по 1 таблетке 2 раза в день.\n"
    "Побочное действие\n"
    "Тошнота, головная боль.\n"
)
DOSE_SECTION = "Способ применения и дозы\nВнутрь по 1 таблетке 2 раза в день."
ADVERSE_SECTION = "Побочное действие\nТошнота, головная боль."


def test_find_headings_keeps_short_titles_and_skips_sentences():
    """Заголовок — короткая строка с заглавной буквы; строки с точкой в конце отсеиваются."""
    titles = [item["title"] for item in pdf_text.find_headings(TEXT)]
    assert titles == ["ИНСТРУКЦИЯ", "Способ применения и дозы", "Побочное действие"]


def test_find_headings_skips_lowercase_long_and_wordy_lines():
    """Строчные, слишком длинные и многословные строки заголовками не считаются."""
    text = "\n".join(
        [
            "внутрь по 1 таблетке",
            "Тошнота, головная боль,",
            "Очень длинная строка " * 6,
            " ".join(["Слово"] * (pdf_text.MAX_TITLE_WORDS + 1)),
            "Рекомендуемая доза:",
        ]
    )
    titles = [item["title"] for item in pdf_text.find_headings(text)]
    # Двоеточие в конце — не признак обычной строки, такой заголовок остаётся
    assert titles == ["Рекомендуемая доза:"]


def test_find_headings_marks_hint_words():
    """Пометка hint ставится только строкам с намёком на дозирование."""
    by_title = {item["title"]: item for item in pdf_text.find_headings(TEXT)}
    assert by_title["Способ применения и дозы"]["hint"] is True
    assert by_title["Побочное действие"]["hint"] is False


def test_find_headings_offsets_point_into_text():
    """offset указывает точное место заголовка в тексте — по нему режутся разделы."""
    for item in pdf_text.find_headings(TEXT):
        assert TEXT[item["offset"] : item["offset"] + len(item["title"])] == item["title"]


def test_find_headings_stops_at_max_headings():
    """Заголовков больше MAX_HEADINGS модель не получает: это лишние токены."""
    text = "\n".join(f"Раздел {number}" for number in range(1, 101))
    headings = pdf_text.find_headings(text)
    assert len(headings) == pdf_text.MAX_HEADINGS
    assert headings[-1]["title"] == f"Раздел {pdf_text.MAX_HEADINGS}"


def test_section_by_headings_cuts_range_between_numbers():
    headings = pdf_text.find_headings(TEXT)
    assert pdf_text.section_by_headings(TEXT, headings, 1, 2) == DOSE_SECTION


def test_section_by_headings_end_minus_one_goes_to_the_end():
    headings = pdf_text.find_headings(TEXT)
    assert pdf_text.section_by_headings(TEXT, headings, 2, -1) == ADVERSE_SECTION


def test_section_by_headings_bad_numbers_give_empty_text():
    headings = pdf_text.find_headings(TEXT)
    assert pdf_text.section_by_headings(TEXT, headings, -1, 1) == ""
    assert pdf_text.section_by_headings(TEXT, headings, 99, 1) == ""


def test_section_by_headings_end_before_start_goes_to_the_end():
    headings = pdf_text.find_headings(TEXT)
    assert pdf_text.section_by_headings(TEXT, headings, 1, 0) == f"{DOSE_SECTION}\n{ADVERSE_SECTION}"


def test_keyword_section_stops_at_the_next_title():
    assert pdf_text.keyword_section(TEXT) == DOSE_SECTION


def test_keyword_section_returns_whole_text_without_keywords():
    """Резервный поиск не нашёл раздел — отдаём всю инструкцию, лишь бы не потерять данные."""
    text = "  Просто текст инструкции без нужных заголовков.  "
    assert pdf_text.keyword_section(text) == "Просто текст инструкции без нужных заголовков."


def test_slice_between_cuts_range_and_strips_spaces():
    assert pdf_text.slice_between("abcdef", 1, 4) == "bcd"
    # Срез [0:8] от «  abcdef  » — это «  abcdef», пробелы по краям убираются
    assert pdf_text.slice_between("  abcdef  ", 0, 8) == "abcdef"


def test_slice_between_negative_start_means_beginning_of_text():
    assert pdf_text.slice_between("abcdef", -5, 3) == "abc"


def test_slice_between_end_before_start_goes_to_the_end():
    assert pdf_text.slice_between("abcdef", 2, 1) == "cdef"
