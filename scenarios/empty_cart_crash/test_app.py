from app import average_item_price


def test_average_non_empty() -> None:
    assert average_item_price([10.0, 20.0]) == 15.0


def test_average_empty_cart() -> None:
    assert average_item_price([]) == 0.0
