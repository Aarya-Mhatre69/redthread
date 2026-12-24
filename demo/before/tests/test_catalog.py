import pytest


def test_list_products(call):
    assert len(call("GET", "/products")["body"]) == 4


@pytest.mark.parametrize("pid,name", [(1, "Red scarf"), (2, "Blue scarf"), (3, "Wool hat"), (4, "Linen shirt")])
def test_get_product(call, pid, name):
    assert call("GET", f"/products/{pid}")["body"]["name"] == name


@pytest.mark.parametrize("pid,available", [(1, True), (3, True), (4, False)])
def test_availability(call, pid, available):
    assert call("GET", f"/products/{pid}")["body"]["available"] is available


@pytest.mark.parametrize("query,count", [("scarf", 2), ("red", 1), ("RED scarf", 1), ("wool", 1), ("shoes", 0)])
def test_search(call, query, count):
    assert len(call("GET", "/search", query=query)["body"]) == count


@pytest.mark.parametrize("path", ["/products/99", "/nothing", "/tracking"])
def test_not_found(call, path):
    assert call("GET", path)["status"] == 404
