"""Bearing-number normalisation (FR-CAT-2, DATABASE.md §3.2).

One function, shared by admin writes, imports and search, so the stored column and the search
term are always normalised the same way: '6205-2RS', '6205 2rs' and '6205.2RS' all become
'62052RS'.

PROVISIONAL until checked against a real catalog export: whether '6205' and '6205-2RS' are one
bearing number or two depends on how the catalog is written today. Changing this rule later
needs a data migration that recomputes bearings.number_normalized.
"""

import re

_NON_ALNUM = re.compile(r"[^0-9A-Z]")


def normalize_bearing_number(value: str) -> str:
    return _NON_ALNUM.sub("", value.upper())


def normalize_city(value: object) -> str | None:
    """'  lahore ', 'LAHORE' and 'Lahore' are stored as 'Lahore' ('d.i. khan' as 'D.I. Khan'),
    so the city filter lists each city once with one spelling. Blank is None."""
    return " ".join(str(value or "").split()).title() or None
