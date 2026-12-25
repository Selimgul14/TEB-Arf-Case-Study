"""Numbers reach the user in Turkish format, and a wrong number in a sentence is noticed."""

from __future__ import annotations

import pytest

from nl2sql import messages
from nl2sql.formatting import fallback_answer, format_number_tr, format_table, number_appears_in


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (7658155.47, "7.658.155,47"),
        (1000000.0, "1.000.000,00"),
        (999.999, "1.000,00"),
        (0.5, "0,50"),
        (-12.3, "-12,30"),
        (2850, "2850"),
        (2025, "2025"),
        (True, "True"),
        (None, ""),
        ("2025-03", "2025-03"),
    ],
)
def test_number_format(value, expected):
    assert format_number_tr(value) == expected


def test_table_has_a_header_and_formatted_cells():
    table = format_table(["ay", "ciro"], [["2025-01", 430492.71], ["2025-02", None]], limit=50)
    assert table == "ay | ciro\n2025-01 | 430.492,71\n2025-02 | "


def test_table_says_how_many_rows_were_left_out():
    table = format_table(["n"], [[1], [2], [3], [4], [5]], limit=2)
    assert table == "n\n1\n2\n... (toplam 5 satır)"


@pytest.mark.parametrize(
    ("value", "text", "expected"),
    [
        (7658155.47, "Toplam ciro 7.658.155,47 TL.", True),
        (7658155.47, "Toplam ciro 7.658.155,74 TL.", False),
        (7658155.47, "Toplam ciro yaklaşık 7,66 milyon TL.", False),
        (107, "Şu anda satışta 107 ürün var.", True),
        (107, "Şu anda satışta yüz yedi ürün var.", False),
        (2850, "Toplam 2.850 sipariş var.", True),
        (1200.0, "1.200 TL", True),
        (1200.0, "1.200,00 TL", True),
        (12.5, "%12,5", True),
        (0.0, "Fark 0 TL.", True),
        (-12.3, "12,30 TL azaldı.", True),
        ("Moda", "En çok iade edilen kategori budur.", True),
        (None, "Kayıt yok.", True),
    ],
)
def test_number_check(value, text, expected):
    assert number_appears_in(value, text) is expected


def test_fallback_for_an_empty_result():
    assert fallback_answer(["ad"], []) == messages.NO_ROWS


def test_fallback_for_a_total_over_nothing():
    assert fallback_answer(["ciro"], [[None]]) == messages.NO_ROWS


def test_fallback_for_a_single_value():
    assert fallback_answer(["ciro"], [[7658155.47]]) == "Sonuç: 7.658.155,47"


def test_fallback_for_a_list():
    rows = [["Moda", 10.0], ["Kitap", 5.5], ["{x}", 1]]
    assert fallback_answer(["kategori", "ciro"], rows) == (
        "Sonuç (3 satır): kategori: Moda, ciro: 10,00; kategori: Kitap, ciro: 5,50; "
        "kategori: {x}, ciro: 1"
    )


def test_fallback_shows_at_most_ten_rows():
    text = fallback_answer(["n"], [[number] for number in range(11)])
    assert text.startswith("Sonuç (11 satır): n: 0; ")
    assert text.endswith("; n: 9; ...")
