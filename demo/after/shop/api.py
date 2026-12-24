from . import catalog, orders
from .errors import HttpError

ROUTES = {
    ("GET", "products"): (catalog.list_products, catalog.get_product),
    ("GET", "search"): (catalog.search_products, None),
    ("GET", "orders"): (orders.list_orders, orders.get_order),
    ("GET", "tracking"): (None, orders.track_order),
    ("POST", "orders"): (orders.create_order, None),
    ("POST", "cancel"): (None, orders.cancel_order),
    ("POST", "refund"): (None, orders.refund_order),
}


def match_route(method, path):
    name, _, arg = path.strip("/").partition("/")
    plain, with_id = ROUTES.get((method, name), (None, None))
    handler = with_id if arg else plain
    if handler is None:
        raise HttpError(404, "Not found")
    return handler, [int(arg)] if arg else []


def error_response(error):
    return {"status": error.status, "error": error.message}


def handle(conn, method, path, **request):
    try:
        handler, args = match_route(method, path)
        return {"status": 200, "body": handler(conn, request, *args)}
    except HttpError as error:
        return error_response(error)
