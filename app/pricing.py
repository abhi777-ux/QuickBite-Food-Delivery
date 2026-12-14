"""Cart pricing rules carried over from the report's Iteration-3 cart module (Appendix B).

FR4: the delivery fee, estimated time and total are shown before checkout.
"""
DELIVERY_FEE = 30          # flat delivery fee in rupees
BASE_ETA_MIN = 25          # base preparation + travel time in minutes
ETA_PER_EXTRA_ITEM = 1     # extra minutes for every item beyond the first
MAX_QTY_PER_ITEM = 20      # sanity limit for one line of the cart


def subtotal(lines) -> float:
    """lines: iterable of (price, qty)."""
    return round(sum(price * qty for price, qty in lines), 2)


def delivery_fee(item_count: int) -> int:
    return DELIVERY_FEE if item_count > 0 else 0


def eta_minutes(item_count: int) -> int:
    if item_count <= 0:
        return 0
    return BASE_ETA_MIN + ETA_PER_EXTRA_ITEM * (item_count - 1)


def summarize(lines) -> dict:
    """Return subtotal, fee, ETA and total for a list of (price, qty) pairs."""
    lines = list(lines)
    count = sum(qty for _, qty in lines)
    sub = subtotal(lines)
    fee = delivery_fee(count)
    return {
        "item_count": count,
        "subtotal": sub,
        "delivery_fee": fee,
        "eta_minutes": eta_minutes(count),
        "total": round(sub + fee, 2),
    }
