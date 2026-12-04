"""Поиск инструкций к БАДам: обход доменов по приоритету и скачивание PDF."""

from __future__ import annotations

from pathlib import Path

from pdf_utils import (
    MAX_PDF_TRIES,
    clean_filename,
    download_pdf,
    pdf_links_on_page,
    search_pages,
)

# Пути и порядок обхода доменов
BASE_DIR = Path(__file__).resolve().parent
INSTRUCTIONS_DIR = BASE_DIR / "instructions"

# Домены в порядке приоритета (официальный сайт производителя ищем отдельным запросом)
PRIORITY_DOMAINS = (
    "aloeapteka.ru",
    "apteka.ru",
    "ozon.ru",
    "wildberries.ru",
    "rlsnet.ru",
    "vidal.ru",
    "piluli.ru",
)


def build_queries(drug_name: str) -> list[str]:
    """Формирует запросы: официальный сайт, домены аптек и общий поиск PDF."""
    queries = [f'"{drug_name}" официальный сайт производителя инструкция']
    queries += [
        f'site:{domain} "{drug_name}" инструкция filetype:pdf'
        for domain in PRIORITY_DOMAINS
    ]
    queries.append(f'"{drug_name}" инструкция filetype:pdf')
    return queries


def find_instruction(drug_name: str, output_dir: Path | None = None) -> Path | None:
    """Ищет и скачивает инструкцию препарата, возвращает путь к PDF или None.

    Порядок поиска: официальный сайт производителя, домены аптек и справочников,
    затем любые другие сайты с описанием. Скачивается первый найденный PDF.
    """
    name = drug_name.strip()
    if not name:
        return None
    destination = (output_dir or INSTRUCTIONS_DIR) / f"{clean_filename(name)}.pdf"
    seen: set[str] = set()  # страницы, которые уже проверяли
    for query in build_queries(name):
        for page in dict.fromkeys(search_pages(query)):
            if page in seen:
                continue
            seen.add(page)
            for link in pdf_links_on_page(page, name)[:MAX_PDF_TRIES]:
                print(f"[поиск] скачиваю PDF: {link}")
                if download_pdf(link, destination):
                    print(f"[готово] инструкция сохранена: {destination}")
                    return destination
    print(f"[поиск] PDF для '{name}' не найден")
    return None


def find_sites(drug_name: str, limit: int = 10) -> list[str]:
    """Собирает адреса сайтов с описанием препарата (без скачивания PDF).

    Запросы идут в том же порядке приоритета, что и при поиске инструкции.
    Возвращается до limit уникальных адресов, найденных в выдаче DuckDuckGo.
    """
    name = drug_name.strip()
    if not name:
        return []
    sites: list[str] = []
    for query in build_queries(name):
        for page in search_pages(query):
            if page not in sites:
                sites.append(page)
            if len(sites) >= limit:
                return sites
    return sites
