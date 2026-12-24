from .db import fetch_product, fetch_products
from .errors import HttpError
from .pricing import format_money


def in_stock(product):
    return product["stock"] > 0


def product_view(product):
    return {
        "id": product["id"],
        "name": product["name"],
        "price": format_money(product["price"]),
        "available": in_stock(product),
    }


def list_products(conn, request):
    return [product_view(p) for p in fetch_products(conn)]


def matches(product, words):
    return all(word in product["name"].lower() for word in words)


def search_products(conn, request):
    words = request["query"].lower().split()
    return [product_view(p) for p in fetch_products(conn) if matches(p, words)]


def get_product(conn, request, product_id):
    product = fetch_product(conn, product_id)
    if product is None:
        raise HttpError(404, "No such product")
    return product_view(product)
