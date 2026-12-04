"""Вспомогательные функции: поиск страниц, сбор PDF-ссылок и скачивание файлов."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from duckduckgo_search import DDGS

# Настройки поиска и скачивания
MAX_RESULTS, MAX_PDF_TRIES, TIMEOUT = 10, 3, 30
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; mcp_bad/1.0)"}


def clean_filename(name: str) -> str:
    """Убирает из названия препарата символы, запрещённые в имени файла."""
    safe = re.sub(r'[\\/:*?"<>|]+', "_", name).strip().strip(".")
    return safe or "instruction"


def search_pages(query: str) -> list[str]:
    """Возвращает страницы из выдачи DuckDuckGo (при сбое — пустой список)."""
    print(f"[поиск] запрос: {query}")
    try:
        results = DDGS().text(query, region="ru-ru", max_results=MAX_RESULTS) or []
    except Exception as error:
        print(f"[поиск] ошибка запроса: {error}")
        return []
    return [str(item["href"]) for item in results if item.get("href")]


# Слова для отсева посторонних PDF и для поиска самих инструкций
JUNK_WORDS = ("cookie", "soglasie", "consent", "politika", "privacy", "personal", "oferta")
INSTRUCTION_WORDS = ("инструкц", "instruction", "аннотац")


def _name_tokens(drug_name: str) -> list[str]:
    """Выделяет значимые слова из названия препарата для проверки ссылок."""
    return [word for word in re.findall(r"\w+", drug_name.lower()) if len(word) >= 3]


def pdf_links_on_page(url: str, drug_name: str = "") -> list[str]:
    """Открывает страницу и собирает ссылки на PDF, похожие на инструкцию."""
    try:
        page = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        page.raise_for_status()
    except Exception as error:
        print(f"[страница] не открылась {url}: {error}")
        return []
    soup = BeautifulSoup(page.text, "html.parser")
    tokens = _name_tokens(drug_name)
    found: list[str] = []
    for tag in soup.find_all("a", href=True):
        link = urljoin(url, tag["href"])
        text = tag.get_text(" ", strip=True).lower()
        haystack = f"{link.lower()} {text}"
        if ".pdf" not in link.lower() or link in found:
            continue
        if any(junk in haystack for junk in JUNK_WORDS):
            continue
        if any(token in haystack for token in tokens) or any(w in haystack for w in INSTRUCTION_WORDS):
            found.append(link)
    return found


def download_pdf(url: str, destination: Path) -> bool:
    """Скачивает файл по ссылке и проверяет, что это действительно PDF."""
    try:
        response = requests.get(url, headers=HEADERS, timeout=TIMEOUT, stream=True)
        response.raise_for_status()
        content = response.content
    except Exception as error:
        print(f"[скачивание] ошибка {url}: {error}")
        return False
    if b"%PDF" not in content[:1024]:
        print(f"[скачивание] ссылка ведёт не на PDF: {url}")
        return False
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(content)
    return True
