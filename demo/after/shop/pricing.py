VAT = {"IN": 18, "DE": 19, "GB": 20, "US": 0}
CODES = {"WELCOME10": 10, "FESTIVE20": 20}


def line_total(item):
    return item["price"] * item["qty"]


def subtotal(items):
    return sum(line_total(item) for item in items)


def discount(amount, code):
    return amount * CODES.get(code, 0) // 100


def tax(amount, country):
    return amount * VAT.get(country, 0) // 100


def format_money(cents):
    return f"{cents // 100}.{cents % 100:02d}"


def order_total(items, country, code=None):
    amount = subtotal(items)
    amount -= discount(amount, code)
    return amount + tax(amount, country)
