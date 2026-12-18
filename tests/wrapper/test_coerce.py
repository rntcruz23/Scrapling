import pytest

from wrapper.extractor import _coerce


@pytest.mark.parametrize(
    "raw, expected",
    [
        # thousands separators (the reported bug)
        ("120.000 €", 120000.0),
        ("120.000", 120000.0),
        ("1.400.000 €", 1400000.0),
        ("120,000", 120000.0),
        ("$1,400,000", 1400000.0),
        ("12.500", 12500.0),
        # both separators: last one is the decimal
        ("1.234,56 €", 1234.56),
        ("1,234.56", 1234.56),
        ("1.234.567,89", 1234567.89),
        # decimal separators
        ("12,5", 12.5),
        ("3.14", 3.14),
        ("0.125", 0.125),
        ("0,99 €", 0.99),
        ("1234.567", 1234.567),
        (",5", 0.5),
        ("100.", 100.0),
        # plain and signed
        ("98000", 98000.0),
        ("-5,5", -5.5),
        ("€ 95 000", 95000.0),
        # unparseable → None instead of an exception
        ("Preço sob consulta", None),
        ("2 - 80", None),
        ("-", None),
        ("1,2,3.4.5", None),
    ],
)
def test_float(raw, expected):
    assert _coerce(raw, "float") == expected


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("120.000 €", 120000),
        ("1.234,56", 1234),
        ("80 m²", 80),
        ("3", 3),
        ("n/a", None),
    ],
)
def test_int(raw, expected):
    assert _coerce(raw, "int") == expected


def test_no_type_and_str():
    assert _coerce(" x ", None) == " x "
    assert _coerce(5, "str") == "5"
    assert _coerce(None, "float") is None
