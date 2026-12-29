"""Sample mini-repo 1: average order calculation crashes on empty cart."""

from __future__ import annotations


def average_item_price(prices: list[float]) -> float:
    return sum(prices) / len(prices)
