"""BR-1 harness: customers never see a stock quantity.

Test data seeds stock with STOCK_SENTINEL. Every customer-facing response, WhatsApp message
and email produced in a test is passed to assert_no_stock_leak(). Add new customer-facing
outputs to this harness in the same pull request that introduces them.
"""

import json
from typing import Any

STOCK_SENTINEL = 987654

_FORMS = (str(STOCK_SENTINEL), f"{STOCK_SENTINEL:,}")  # "987654", "987,654"


def _as_text(payload: Any) -> str:
    if isinstance(payload, bytes):
        return payload.decode("utf-8", errors="replace")
    if isinstance(payload, str):
        return payload
    return json.dumps(payload, default=str)


def assert_no_stock_leak(*payloads: Any) -> None:
    for payload in payloads:
        text = _as_text(payload)
        for form in _FORMS:
            assert form not in text, f"BR-1 violation: stock sentinel {form!r} found in output"
