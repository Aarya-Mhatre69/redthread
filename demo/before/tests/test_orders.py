import pytest


@pytest.mark.parametrize("country,total", [("IN", "28.32"), ("DE", "28.56"), ("GB", "28.80"), ("US", "24.00")])
def test_get_order_total(call, add_orders, country, total):
    assert call("GET", f"/orders/{add_orders(1, country)}")["body"]["total"] == total


@pytest.mark.parametrize("status", ["paid", "shipped", "delivered", "cancelled"])
def test_get_order_status(call, add_orders, status):
    assert call("GET", f"/orders/{add_orders(1, status=status)}")["body"]["status"] == status


def test_get_order_items(call, add_orders):
    assert call("GET", f"/orders/{add_orders(1)}")["body"]["items"] == [{"name": "Red scarf", "qty": 2}]


def test_cancel_order(call, add_orders):
    assert call("POST", f"/cancel/{add_orders(1)}")["body"]["status"] == "cancelled"


@pytest.mark.parametrize("status", ["shipped", "delivered", "cancelled"])
def test_cancel_too_late(call, add_orders, status):
    assert call("POST", f"/cancel/{add_orders(1, status=status)}")["status"] == 409


@pytest.mark.parametrize("country,days", [("IN", 3), ("DE", 5), ("GB", 5), ("US", 7)])
def test_track_order(call, add_orders, country, days):
    assert call("GET", f"/tracking/{add_orders(1, country)}")["body"]["days"] == days


def test_list_orders(call, add_orders):
    add_orders(40)
    assert len(call("GET", "/orders")["body"]) == 40


@pytest.mark.parametrize("path", ["/orders/77", "/tracking/77"])
def test_missing_order(call, path):
    assert call("GET", path)["status"] == 404


@pytest.mark.parametrize("path", ["/orders", "/orders/1", "/tracking/1"])
def test_sign_in_required(call, add_orders, path):
    add_orders(1)
    assert call("GET", path, token="nobody")["status"] == 401
