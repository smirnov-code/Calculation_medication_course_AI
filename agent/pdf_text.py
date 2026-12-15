"""Работа с PDF инструкции: текст, вероятные заголовки и вырезание раздела."""

from __future__ import annotations

from pathlib import Path

import pymupdf

# Заголовок раздела — короткая строка без точки в конце
MAX_TITLE_LEN = 90
MAX_TITLE_WORDS = 12

# Больше заголовков модели за раз не показываем: это лишние токены
MAX_HEADINGS = 80

# Подсказка модели: раздел почти всегда содержит одно из этих слов
HINT_WORDS = ("доз", "применен", "режим")

# Резервный поиск по ключевым словам, если модель не нашла раздел
DOSE_TITLES = ("Способ применения и дозы", "Режим дозирования", "Способ применения")
NEXT_TITLES = (
    "Побочное действие",
    "Побочные действия",
    "Противопоказания",
    "Передозировка",
    "Особые указания",
    "Меры предосторожности",
    "Взаимодействие с другими",
    "Применение при беременности",
)


def extract_text(path: Path) -> str:
    """Возвращает весь текст PDF-файла одной строкой по страницам.

    Args:
        path: Путь к скачанной инструкции в формате PDF.

    Returns:
        Текст всех страниц через перевод строки.
    """
    with pymupdf.open(str(path)) as document:
        return "\n".join(page.get_text("text") for page in document)


def find_headings(text: str) -> list[dict]:
    """Находит вероятные заголовки разделов и их позиции в тексте.

    Заголовок в PDF — отдельная короткая строка без точки и запятой в конце,
    начинающаяся с заглавной буквы. Позиции нужны, чтобы вырезать текст между
    разделами по выбору модели, а не угадывать формулировки.

    Args:
        text: Полный текст инструкции.

    Returns:
        Список словарей {"title", "offset", "hint"} по порядку в тексте.
    """
    headings: list[dict] = []
    cursor = 0
    for line in text.splitlines():
        title = line.strip()
        if not title or len(title) > MAX_TITLE_LEN:
            continue
        if len(title.split()) > MAX_TITLE_WORDS:
            continue
        # Точка и запятая — признак обычной строки текста; двоеточие бывает
        # у заголовков вида «Рекомендуемая доза:», поэтому его не отбрасываем
        if not title[0].isupper() or title.endswith((",", ".")):
            continue

        position = text.find(title, cursor)
        if position == -1:
            continue
        cursor = position + len(title)

        lowered = title.lower()
        headings.append(
            {
                "title": title,
                "offset": position,
                "hint": any(word in lowered for word in HINT_WORDS),
            }
        )
        if len(headings) >= MAX_HEADINGS:
            break
    return headings


def slice_between(text: str, start: int, end: int) -> str:
    """Вырезает фрагмент текста между двумя позициями без обрезки по длине.

    Args:
        text: Полный текст инструкции.
        start: Позиция начала раздела.
        end: Позиция начала следующего раздела (или конец текста).

    Returns:
        Фрагмент инструкции от начала раздела до следующего заголовка.
    """
    begin = max(0, start)
    stop = end if end > begin else len(text)
    return text[begin:stop].strip()


def section_by_headings(text: str, headings: list[dict], start: int, end: int) -> str:
    """Возвращает текст раздела по номерам выбранных моделью заголовков.

    Args:
        text: Полный текст инструкции.
        headings: Список заголовков из find_headings.
        start: Номер заголовка, с которого начинается раздел о дозах.
        end: Номер заголовка следующего раздела или -1, если раздел последний.

    Returns:
        Текст раздела; пустая строка, если номера некорректны.
    """
    if not 0 <= start < len(headings):
        return ""
    begin = headings[start]["offset"]
    stop = len(text)
    if 0 <= end < len(headings) and headings[end]["offset"] > begin:
        stop = headings[end]["offset"]
    return slice_between(text, begin, stop)


def keyword_section(text: str) -> str:
    """Резервный поиск раздела о дозах по ключевым словам.

    Если ни заголовок раздела, ни следующий раздел не найдены, возвращается
    вся инструкция целиком: лучше дороже, но без потери данных.

    Args:
        text: Полный текст инструкции.

    Returns:
        Фрагмент инструкции про дозирование или весь текст.
    """
    lowered = text.lower()
    start = -1
    for title in DOSE_TITLES:
        position = lowered.find(title.lower())
        if position != -1 and (start == -1 or position < start):
            start = position
    if start == -1:
        return text.strip()

    end = len(text)
    for title in NEXT_TITLES:
        position = lowered.find(title.lower(), start + 10)
        if position != -1:
            end = min(end, position)
    return slice_between(text, start, end)
