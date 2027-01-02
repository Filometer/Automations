from decimal import Decimal

import pytest

from app.orders import parse_amount


def test_commas_are_accepted():
    assert parse_amount(" 45,000.50 ") == Decimal("45000.50")


@pytest.mark.parametrize("text", ["", "abc", "0", "-5", "NaN", "10.999", "1e20"])
def test_bad_amounts_are_refused(text):
    with pytest.raises(ValueError):
        parse_amount(text)
