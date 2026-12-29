from billing import shipping_fee


def test_shipping_under_threshold() -> None:
    assert shipping_fee(450.0) == 49.0


def test_shipping_at_free_threshold() -> None:
    assert shipping_fee(500.0) == 0.0
