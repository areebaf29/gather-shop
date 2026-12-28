"""Price display in Indian rupees.

The dataset's UnitPrice is in British pounds (a UK retailer, 2010-2011).
The app converts at a fixed illustrative rate so prices read naturally for
an Indian shopper. It is not a live rate.
"""
# Illustrative fixed rate: mid-market GBP/INR was about 121.75 on 28 Nov 2026
# (exchangerates.org.uk / currsy.com). Rounded to a stable whole number.
GBP_TO_INR = 122.0


def to_inr(gbp: float) -> int:
    """Whole rupees. `round` of a float is an int, and the grouping helper below
    needs an int, so the annotation says int."""
    return round(gbp * GBP_TO_INR)


def _indian_grouping(n: int) -> str:
    """122000 -> '1,22,000' (Indian digit grouping)."""
    s = str(n)
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    groups: list[str] = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join(groups) + "," + tail


def inr_str(gbp: float) -> str:
    return f"₹{_indian_grouping(to_inr(gbp))}"
