from .auth import check_permission, current_user, require_admin
from .db import fetch_items, fetch_order, fetch_orders, fetch_product, run_write
from .errors import HttpError
from .pricing import fmt_money, order_total
from .shipping import quote


def load_order(conn, order_id):
    order = fetch_order(conn, order_id)
    if order is None:
        raise HttpError(404, "No such order")
    return order


def order_view(order, items):
    return {
        "id": order["id"],
        "status": order["status"],
        "items": [{"name": i["name"], "qty": i["qty"]} for i in items],
        "total": fmt_money(order_total(items, order["country"])),
    }


def get_order(conn, request, order_id):
    user = current_user(conn, request)
    order = load_order(conn, order_id)
    check_permission(user, order)
    return order_view(order, fetch_items(conn, [order_id]))


def list_orders(conn, request):
    user = current_user(conn, request)
    orders = fetch_orders(conn, user["id"])
    items = fetch_items(conn, [o["id"] for o in orders])
    return [order_view(o, [i for i in items if i["order_id"] == o["id"]]) for o in orders]


def set_status(conn, order_id, status):
    run_write(conn, "UPDATE orders SET status=? WHERE id=?", (status, order_id))


def cancel_order(conn, request, order_id):
    user = current_user(conn, request)
    order = load_order(conn, order_id)
    check_permission(user, order)
    if order["status"] != "paid":
        raise HttpError(409, "Too late to cancel")
    set_status(conn, order_id, "cancelled")
    return {"id": order_id, "status": "cancelled"}


def track_order(conn, request, order_id):
    user = current_user(conn, request)
    order = load_order(conn, order_id)
    check_permission(user, order)
    return {"status": order["status"], **quote(order["country"], fetch_items(conn, [order_id]))}


def refund_order(conn, request, order_id):
    user = current_user(conn, request)
    require_admin(user)
    order = load_order(conn, order_id)
    set_status(conn, order["id"], "refunded")
    return {"id": order_id, "status": "refunded"}


def validate_cart(cart):
    if not cart:
        raise HttpError(400, "Cart is empty")
    if any(line["qty"] < 1 for line in cart):
        raise HttpError(400, "Quantity must be at least 1")


def reserve_stock(conn, product, qty):
    if product["stock"] < qty:
        raise HttpError(409, "Not enough stock")
    run_write(conn, "UPDATE products SET stock=stock-? WHERE id=?", (qty, product["id"]))


def create_order(conn, request):
    user = current_user(conn, request)
    validate_cart(request["cart"])
    order_id = run_write(
        conn,
        "INSERT INTO orders(user_id, status, country) VALUES(?, 'paid', ?)",
        (user["id"], request["country"]),
    )
    for line in request["cart"]:
        reserve_stock(conn, fetch_product(conn, line["id"]), line["qty"])
        run_write(conn, "INSERT INTO items VALUES(?,?,?)", (order_id, line["id"], line["qty"]))
    return {"id": order_id}
