import pytest

from shop import db
from shop.api import handle

PRODUCTS = [("Red scarf", 1200, 90), ("Blue scarf", 1300, 90), ("Wool hat", 900, 5), ("Linen shirt", 4500, 0)]


@pytest.fixture
def conn():
    c = db.connect()
    c.execute("INSERT INTO users VALUES(1,'Asha','customer','asha'),(2,'Ravi','admin','ravi')")
    c.executemany("INSERT INTO products(name,price,stock) VALUES(?,?,?)", PRODUCTS)
    return c


@pytest.fixture
def add_orders(conn):
    def add(n, country="IN", status="paid"):
        for _ in range(n):
            oid = conn.execute(
                "INSERT INTO orders(user_id,status,country) VALUES(1,?,?)", (status, country)
            ).lastrowid
            conn.execute("INSERT INTO items VALUES(?,1,2)", (oid,))
        return oid
    return add


@pytest.fixture
def call(conn):
    def send(method, path, token="asha", **request):
        return handle(conn, method, path, headers={"Authorization": f"Bearer {token}"}, **request)
    return send
