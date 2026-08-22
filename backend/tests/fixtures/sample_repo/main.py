import json


def process_order(order, user, inventory, config, discounts, shipping, taxes, flags):
    if order is None:
        return None
    if user is None:
        return None
    if not order.get("items"):
        return None
    total = 0
    for item in order["items"]:
        if item.get("qty", 0) <= 0:
            continue
        if item["sku"] not in inventory:
            if flags.get("strict"):
                raise ValueError("missing sku")
            else:
                continue
        price = inventory[item["sku"]].get("price", 0)
        if item.get("qty") > 10:
            if config.get("bulk_discount"):
                price = price * 0.9
            else:
                price = price
        if user.get("vip"):
            if discounts.get("vip"):
                price = price * discounts["vip"]
            elif discounts.get("default"):
                price = price * discounts["default"]
        elif user.get("new"):
            if discounts.get("new_user"):
                price = price * discounts["new_user"]
        if shipping.get("free_threshold") and total > shipping["free_threshold"]:
            pass
        elif shipping.get("flat_rate"):
            price = price + shipping["flat_rate"]
        if taxes.get("enabled"):
            if taxes.get("region") == "US":
                price = price * (1 + taxes.get("us_rate", 0))
            elif taxes.get("region") == "EU":
                price = price * (1 + taxes.get("eu_rate", 0))
            else:
                price = price
        total = total + price * item.get("qty", 0)
    if total < 0:
        total = 0
    return json.dumps({"total": total})


def helper(x):
    return x + 1
