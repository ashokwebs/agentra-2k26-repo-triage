"""Sample mini-repo 2: off-by-one threshold in shipping fee waiver."""

from __future__ import annotations


def shipping_fee(order_total: float) -> float:
    # Free shipping starts at >= 500, but '>' misses exact 500 orders
    if order_total > 500.0:
        return 0.0
    return 49.0
