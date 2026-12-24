from .db import fetch_user_by_token
from .errors import HttpError


def read_token(request):
    return request.get("headers", {}).get("Authorization", "").removeprefix("Bearer ")


def current_user(conn, request):
    user = fetch_user_by_token(conn, read_token(request))
    if user is None:
        raise HttpError(401, "Sign in first")
    return user


def is_admin(user):
    return user["role"] == "admin"


def check_permission(user, order):
    """Only the owner of an order, or an admin, may see or change it."""
    if order["user_id"] != user["id"] and not is_admin(user):
        raise HttpError(403, "This order belongs to someone else")


def require_admin(user):
    if not is_admin(user):
        raise HttpError(403, "Admins only")
