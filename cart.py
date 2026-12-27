"""Cart state helpers (pure functions, so they are easy to test).

A cart is a dict of StockCode -> quantity. A line only exists while its
quantity is positive: adding -1 to a line of 1 removes it, so no path can
leave a cart holding a negative quantity.
"""

# A shared cart link is a URL someone else can write. Past this many lines the
# rest is ignored rather than rendered.
MAX_CART_LINES = 200


def add(cart: dict, code: str, qty: int = 1) -> dict:
    cart = dict(cart)
    total = cart.get(code, 0) + qty
    if total <= 0:
        cart.pop(code, None)
    else:
        cart[code] = total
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


def line_inr(price_gbp: float, qty: int, gbp_to_inr) -> int:
    """One line in whole rupees: the amount the cart page shows for that line."""
    return round(price_gbp * qty * gbp_to_inr)


def total_inr(cart: dict, price_gbp: dict, gbp_to_inr) -> int:
    """Cart total in whole rupees given a StockCode -> GBP price map.

    The sum of the rounded lines, not a rounding of the sum: the total has to
    equal what the lines add up to on the page. Rounding once at the end gave a
    different number, so the helper and the cart disagreed.
    """
    return sum(line_inr(price_gbp[c], q, gbp_to_inr)
               for c, q in cart.items() if c in price_gbp)


def parse_cart_param(value: str, limit: int = MAX_CART_LINES) -> dict:
    """Parse a shareable cart string like '85123A,20725,20725' -> {code: qty}.

    At most `limit` lines are read. The parameter comes from the address bar,
    so its length is not under our control.
    """
    cart: dict = {}
    for token in (value or "").split(",")[:limit]:
        code = token.strip().upper()
        if code:
            cart[code] = cart.get(code, 0) + 1
    return cart


def to_cart_param(cart: dict) -> str:
    return ",".join(c for c, q in cart.items() for _ in range(q))
