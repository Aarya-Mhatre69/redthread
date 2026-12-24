import pytest

from shop import pricing

ITEMS = [{"price": 1000, "qty": 2}, {"price": 500, "qty": 1}]


def test_subtotal():
    assert pricing.subtotal(ITEMS) == 2500


@pytest.mark.parametrize("country,total", [("IN", 2950), ("DE", 2975), ("GB", 3000), ("US", 2500), ("ZZ", 2500)])
def test_total_by_country(country, total):
    assert pricing.order_total(ITEMS, country) == total


@pytest.mark.parametrize("code,total", [("WELCOME10", 2250), ("FESTIVE20", 2000), ("NOPE", 2500), (None, 2500)])
def test_discount_codes(code, total):
    assert pricing.order_total(ITEMS, "US", code) == total


@pytest.mark.parametrize("amount,country,due", [(100, "IN", 18), (100, "US", 0), (0, "IN", 0)])
def test_tax(amount, country, due):
    assert pricing.tax(amount, country) == due
