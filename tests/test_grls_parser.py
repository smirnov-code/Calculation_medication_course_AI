"""Тесты разбора HTML ГРЛС (mcps\\mcp_grls\\grls_parser.py) по сохранённой фикстуре, без сети."""

from __future__ import annotations

from pathlib import Path

import grls_parser

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "grls_search.html"


def fixture_html() -> str:
    """Текст сохранённой страницы результатов поиска."""
    return FIXTURE.read_text(encoding="utf-8")


def test_variants_reads_rows_with_enough_cells():
    found = grls_parser.variants(fixture_html())
    assert len(found) == 2
    first = found[0]
    assert first["name"] == "Аевит"
    assert first["mnn"] == "Ретинол + Токоферол"
    assert first["form"] == "капсулы 200 мг №30"
    assert first["holder"] == "ООО «Фармстандарт»"
    assert first["country"] == "Россия"
    assert first["reg"] == "ЛП-№(010652)-(РГ-RU)"
    assert first["state"] == "Действующее"
    assert first["guid"] == "a1b2c3d4-1111-2222-3333-444455556666"


def test_variants_keeps_order_of_rows():
    guids = [item["guid"] for item in grls_parser.variants(fixture_html())]
    assert guids == [
        "a1b2c3d4-1111-2222-3333-444455556666",
        "b2c3d4e5-aaaa-bbbb-cccc-ddddeeeeffff",
    ]


def test_variants_skips_short_rows():
    """Строка, где ячеек меньше, чем нужно для состояния, в выдачу не попадает."""
    names = [item["name"] for item in grls_parser.variants(fixture_html())]
    assert "Строка без остальных ячеек" not in names


def test_variants_gives_empty_guid_when_onclick_is_missing():
    cells = "".join(f"<td>{number}</td>" for number in range(11))
    html = f'<table id="{grls_parser.TABLE_ID}"><tr>{cells}</tr></table>'
    found = grls_parser.variants(html)
    assert len(found) == 1
    assert found[0]["guid"] == ""


def test_variants_without_table_gives_empty_list():
    assert grls_parser.variants("<html><body>Ничего не найдено</body></html>") == []


def test_found_total_reads_number_from_label():
    assert grls_parser.found_total(fixture_html()) == 2


def test_found_total_zero_when_label_is_missing():
    assert grls_parser.found_total("<html><body></body></html>") == 0


def test_found_total_ignores_spaces_inside_number():
    html = f'<span id="{grls_parser.TOTAL_ID}">Найдено: 1 234</span>'
    assert grls_parser.found_total(html) == 1234
