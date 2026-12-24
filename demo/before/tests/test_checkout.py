import pytest


@pytest.mark.parametrize("cart", [[(1, 1)], [(1, 2), (2, 1)], [(3, 5)], [(1, 1), (2, 1), (3, 1)]])
def test_create_order(call, cart):
    lines = [{"id": i, "qty": q} for i, q in cart]
    assert call("POST", "/orders", cart=lines, country="IN")["status"] == 200


@pytest.mark.parametrize("cart", [[], [(1, 0)], [(1, 2), (2, -1)]])
def test_bad_cart(call, cart):
    lines = [{"id": i, "qty": q} for i, q in cart]
    assert call("POST", "/orders", cart=lines, country="IN")["status"] == 400


@pytest.mark.parametrize("pid,qty", [(4, 1), (3, 6)])
def test_out_of_stock(call, pid, qty):
    assert call("POST", "/orders", cart=[{"id": pid, "qty": qty}], country="IN")["status"] == 409
