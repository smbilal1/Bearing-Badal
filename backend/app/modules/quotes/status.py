"""Quote status machine (FR-Q-6, ARCHITECTURE.md §4.6): the allowed transitions, in one place.

requested -> quoted -> closed, and cancelled from either open state. closed and cancelled are
final.
"""

ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "requested": frozenset({"quoted", "cancelled"}),
    "quoted": frozenset({"closed", "cancelled"}),
    "closed": frozenset(),
    "cancelled": frozenset(),
}


def can_transition(from_status: str, to_status: str) -> bool:
    return to_status in ALLOWED_TRANSITIONS.get(from_status, frozenset())


def format_reference(n: int) -> str:
    """QR-000123. Never truncates: from 1,000,000 the number is used as is (DATABASE.md §3.3),
    unlike SQL lpad, which would cut it and produce duplicates."""
    if n < 1:
        raise ValueError("Quote reference numbers start at 1.")
    return f"QR-{n:06d}"
