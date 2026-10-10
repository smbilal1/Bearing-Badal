"""LIKE/ILIKE pattern helpers. User input is escaped so '%' and '_' match literally."""


def escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def contains_pattern(term: str) -> str:
    return f"%{escape_like(term)}%"


def prefix_pattern(term: str) -> str:
    return f"{escape_like(term)}%"
