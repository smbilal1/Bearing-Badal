import pytest

from tests.br1 import STOCK_SENTINEL, assert_no_stock_leak


def test_clean_outputs_pass() -> None:
    assert_no_stock_leak({"available": True}, "Available", b'{"available": false}')


@pytest.mark.parametrize(
    "leaky",
    [
        {"option": {"stock": STOCK_SENTINEL}},
        [{"qty": STOCK_SENTINEL}],
        f"Only {STOCK_SENTINEL} left",
        f"Only {STOCK_SENTINEL:,} left",
        f'{{"remaining": {STOCK_SENTINEL}}}'.encode(),
    ],
)
def test_sentinel_is_detected(leaky: object) -> None:
    with pytest.raises(AssertionError, match="BR-1 violation"):
        assert_no_stock_leak(leaky)
