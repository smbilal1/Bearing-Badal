"""One page of rows and the total in a single database round trip (added 2026-11-26).

The total rides along on every row as count(*) OVER (), computed over all matching rows before
OFFSET/LIMIT. Only a page past the end (no rows to carry the total) needs the separate count.
Not for SELECT DISTINCT or set operations: the window would count the wrong rows.
"""

from typing import Any

from sqlalchemy import Row, Select, func
from sqlalchemy.ext.asyncio import AsyncSession


async def fetch_page(
    session: AsyncSession,
    stmt: Select[Any],
    count_stmt: Select[Any],
    *,
    offset: int,
    limit: int | None,
) -> tuple[list[tuple[Any, ...]], int]:
    """Returns (rows without the total column, total). `stmt` is the ordered select without
    offset/limit; `count_stmt` counts the same rows (used only for an empty page)."""
    paged = stmt.add_columns(func.count().over().label("page_total")).offset(offset)
    if limit is not None:
        paged = paged.limit(limit)
    rows: list[Row[Any]] = list((await session.execute(paged)).all())
    if rows:
        return [tuple(row)[:-1] for row in rows], int(rows[0][-1])
    if offset == 0:
        return [], 0
    return [], int((await session.execute(count_stmt)).scalar_one())
