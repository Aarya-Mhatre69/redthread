"""Tiny SQLite layer. Every read goes through run_query."""
import sqlite3

SCHEMA = """
CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, role TEXT, token TEXT);
CREATE TABLE products(id INTEGER PRIMARY KEY, name TEXT, price INTEGER, stock INTEGER);
CREATE TABLE orders(id INTEGER PRIMARY KEY, user_id INTEGER, status TEXT, country TEXT);
CREATE TABLE items(order_id INTEGER, product_id INTEGER, qty INTEGER);
"""


def connect():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def run_query(conn, sql, args=()):
    return [dict(row) for row in conn.execute(sql, args)]


def run_write(conn, sql, args=()):
    return conn.execute(sql, args).lastrowid


def fetch_user_by_token(conn, token):
    rows = run_query(conn, "SELECT * FROM users WHERE token=?", (token,))
    return rows[0] if rows else None


def fetch_product(conn, product_id):
    rows = run_query(conn, "SELECT * FROM products WHERE id=?", (product_id,))
    return rows[0] if rows else None


def fetch_products(conn):
    return run_query(conn, "SELECT * FROM products ORDER BY id")


def fetch_order(conn, order_id):
    rows = run_query(conn, "SELECT * FROM orders WHERE id=?", (order_id,))
    return rows[0] if rows else None


def fetch_orders(conn, user_id):
    return run_query(conn, "SELECT * FROM orders WHERE user_id=? ORDER BY id", (user_id,))


def fetch_items(conn, order_ids):
    marks = ",".join("?" * len(order_ids))
    return run_query(
        conn,
        "SELECT items.*, products.name, products.price FROM items "
        f"JOIN products ON products.id = items.product_id WHERE order_id IN ({marks})",
        tuple(order_ids),
    )
