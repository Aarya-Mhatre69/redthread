ZONES = {"IN": 1, "DE": 2, "GB": 2, "US": 3}


def zone_for(country):
    return ZONES.get(country, 4)


def parcel_weight(items):
    return sum(item["qty"] for item in items) * 250


def shipping_cost(country, weight):
    return zone_for(country) * 200 + weight // 500 * 50


def delivery_days(country):
    return 1 + zone_for(country) * 2


def quote(country, items):
    return {"cost": shipping_cost(country, parcel_weight(items)), "days": delivery_days(country)}
