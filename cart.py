"""Cart state helpers (pure functions, so they are easy to test).

A cart is a dict of StockCode -> quantity.
"""


def add(cart: dict, code: str, qty: int = 1) -> dict:
    cart = dict(cart)
    cart[code] = cart.get(code, 0) + qty
    return cart


def remove(cart: dict, code: str) -> dict:
    cart = dict(cart)
    cart.pop(code, None)
    return cart


def set_qty(cart: dict, code: str, qty: int) -> dict:
    cart = dict(cart)
    if qty <= 0:
        cart.pop(code, None)
    else:
        cart[code] = qty
    return cart


def count(cart: dict) -> int:
    return sum(cart.values())


def total_inr(cart: dict, price_gbp: dict, gbp_to_inr) -> int:
    """Cart total in whole rupees given a StockCode -> GBP price map."""
    return round(sum(price_gbp[c] * q for c, q in cart.items() if c in price_gbp)
                 * gbp_to_inr)


def parse_cart_param(value: str) -> dict:
    """Parse a shareable cart string like '85123A,20725,20725' -> {code: qty}."""
    cart: dict = {}
    for token in (value or "").split(","):
        code = token.strip().upper()
        if code:
            cart[code] = cart.get(code, 0) + 1
    return cart


def to_cart_param(cart: dict) -> str:
    return ",".join(c for c, q in cart.items() for _ in range(q))
