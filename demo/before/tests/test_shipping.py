import pytest

from shop import shipping


@pytest.mark.parametrize("country,zone", [("IN", 1), ("DE", 2), ("GB", 2), ("US", 3), ("BR", 4)])
def test_zone(country, zone):
    assert shipping.zone_for(country) == zone


@pytest.mark.parametrize("country,days", [("IN", 3), ("DE", 5), ("US", 7), ("BR", 9)])
def test_delivery_days(country, days):
    assert shipping.delivery_days(country) == days


@pytest.mark.parametrize("country,qty,cost", [("IN", 1, 200), ("IN", 4, 300), ("DE", 2, 450), ("US", 2, 650)])
def test_quote(country, qty, cost):
    assert shipping.quote(country, [{"qty": qty}])["cost"] == cost
