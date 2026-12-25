"""Тесты поиска колонок Excel (agent\\excel_processor.py) на таблицах в памяти."""

from __future__ import annotations

import pandas as pd
import pytest

from excel_processor import (
    _is_type_column,
    _type_key,
    find_maker_column,
    find_name_column,
    find_type_column,
)


def test_type_key_strips_spaces_and_lowercases():
    assert _type_key(" ОТС ") == "отс"
    assert _type_key("RX") == "rx"
    assert _type_key("Бад") == "бад"


def test_type_key_turns_empty_cells_into_empty_string():
    assert _type_key(None) == ""
    assert _type_key(float("nan")) == ""


def test_is_type_column_true_when_all_values_are_types():
    """Типы бывают русскими и латиницей; пустые ячейки колонке не мешают."""
    assert _is_type_column(pd.Series(["отс", "рх", "БАД", "OTC", None])) is True


def test_is_type_column_false_for_mixed_and_empty_columns():
    assert _is_type_column(pd.Series(["отс", "таблетки"])) is False
    assert _is_type_column(pd.Series([None, None])) is False


def test_find_type_column_by_name():
    df = pd.DataFrame({"Номенклатура": ["Аевит"], "отс/рх/бад": ["отс"], "Количество": [1]})
    assert find_type_column(df) == "отс/рх/бад"


def test_find_type_column_by_values_when_name_is_unusual():
    """Колонка называется не по-нашему, но значения в ней — только типы препаратов."""
    df = pd.DataFrame({"Номенклатура": ["Аевит", "Агалатес"], "Признак": ["отс", "рх"], "Количество": [1, 2]})
    assert find_type_column(df) == "Признак"


def test_find_type_column_raises_when_there_is_no_type_column():
    df = pd.DataFrame({"Номенклатура": ["Аевит"], "Количество": [1]})
    with pytest.raises(ValueError, match="Не найдена колонка с типами"):
        find_type_column(df)


def test_find_name_column_accepts_nomenclature_and_nazvanie():
    assert find_name_column(pd.DataFrame({"Номенклатура": ["Аевит"]})) == "Номенклатура"
    # Пробелы и регистр в шапке не важны
    assert find_name_column(pd.DataFrame({" Название ": ["Аевит"]})) == " Название "


def test_find_name_column_raises_when_column_is_missing():
    with pytest.raises(ValueError, match="Не найдена колонка с названием"):
        find_name_column(pd.DataFrame({"Товар": ["Аевит"]}))


def test_find_maker_column_returns_column_or_none():
    assert find_maker_column(pd.DataFrame({"Производитель": ["Фармстандарт"]})) == "Производитель"
    assert find_maker_column(pd.DataFrame({"Номенклатура": ["Аевит"]})) is None
