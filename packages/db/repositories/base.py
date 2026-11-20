"""Generic async base repository with keyset pagination and dialect helpers.

Callers: All packages/db/repositories/* classes and UnitOfWork.
Constraints: Portable across PostgreSQL and SQLite; keyset pagination only.
"""

from __future__ import annotations

import base64
import binascii
import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Generic, TypeVar, cast

from sqlalchemy import CursorResult, Result, and_, or_, select
from sqlalchemy.exc import UnboundExecutionError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute
from sqlalchemy.sql.elements import ColumnElement

from packages.contracts.errors import AppError, ErrorCode
from packages.db.base import Base

ModelT = TypeVar("ModelT", bound=Base)


def ensure_utc(dt: datetime) -> datetime:
    """Normalize naive or offset-aware datetimes to timezone-aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def is_postgresql(session: AsyncSession) -> bool:
    """Return True when the session is bound to a PostgreSQL dialect."""
    try:
        bind = session.get_bind()
    except UnboundExecutionError:
        return False
    dialect = getattr(bind, "dialect", None)
    return getattr(dialect, "name", None) == "postgresql"


def cursor_rowcount(result: Result[Any]) -> int:
    """Return integer rowcount from an UPDATE or DELETE execution result."""
    return int(cast(CursorResult[Any], result).rowcount or 0)


def encode_cursor(payload: dict[str, Any]) -> str:
    """Encode a keyset cursor payload dict into a compact opaque token."""
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _cursor_error(msg: str = "Invalid pagination cursor") -> AppError:
    return AppError(ErrorCode.VALIDATION_ERROR, msg)


def decode_cursor(cursor: str) -> dict[str, Any]:
    """Decode an opaque keyset pagination cursor, raising AppError if malformed."""
    if not cursor or not isinstance(cursor, str):
        raise _cursor_error()
    padding = "=" * (-len(cursor) % 4)
    try:
        raw = base64.urlsafe_b64decode((cursor + padding).encode("ascii"))
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, binascii.Error, UnicodeDecodeError) as exc:
        raise _cursor_error() from exc
    if not isinstance(data, dict):
        raise _cursor_error()
    return data


def _serialize_cursor_value(value: Any) -> tuple[str, Any]:
    if isinstance(value, datetime):
        return ("dt", ensure_utc(value).isoformat())
    if isinstance(value, int) and not isinstance(value, bool):
        return ("int", value)
    if isinstance(value, str):
        return ("str", value)
    raise _cursor_error(f"Unsupported cursor column type: {type(value).__name__}")


def _deserialize_cursor_value(kind: str, raw: Any) -> Any:
    if kind == "dt" and isinstance(raw, str):
        try:
            return ensure_utc(datetime.fromisoformat(raw))
        except ValueError as exc:
            raise _cursor_error("Invalid datetime pagination cursor") from exc
    if kind == "int" and isinstance(raw, int) and not isinstance(raw, bool):
        return raw
    if kind == "str" and isinstance(raw, str):
        return raw
    raise _cursor_error("Invalid pagination cursor payload")


@dataclass(frozen=True, slots=True)
class KeysetPage(Generic[ModelT]):
    """Result page produced by cursor-based keyset pagination."""

    items: list[ModelT]
    next_cursor: str | None = None
    has_more: bool = False


class BaseRepo(Generic[ModelT]):
    """Typed async repository providing CRUD and keyset pagination primitives."""

    def __init__(self, session: AsyncSession, model: type[ModelT]) -> None:
        self.session = session
        self.model = model

    async def get(self, entity_id: Any) -> ModelT | None:
        """Fetch an entity by primary key or return None."""
        return await self.session.get(self.model, entity_id)

    async def add(self, instance: ModelT, *, flush: bool = True) -> ModelT:
        """Persist an ORM instance and optionally flush to assign defaults/check FKs."""
        self.session.add(instance)
        if flush:
            await self.session.flush()
        return instance

    async def add_all(
        self, instances: Sequence[ModelT], *, flush: bool = True
    ) -> list[ModelT]:
        """Persist multiple ORM instances and optionally flush them."""
        items = list(instances)
        self.session.add_all(items)
        if flush:
            await self.session.flush()
        return items

    async def list(
        self,
        *criteria: ColumnElement[bool],
        order_by: Sequence[Any] = (),
        limit: int | None = None,
        offset: int = 0,
    ) -> list[ModelT]:
        """Return rows matching criteria with optional ordering, offset, and limit."""
        stmt = select(self.model)
        if criteria:
            stmt = stmt.where(*criteria)
        if order_by:
            stmt = stmt.order_by(*order_by)
        if offset > 0:
            stmt = stmt.offset(offset)
        if limit is not None:
            stmt = stmt.limit(limit)
        result = await self.session.scalars(stmt)
        return list(result.all())

    async def paginate(
        self,
        *,
        cursor: str | None = None,
        limit: int = 20,
        criteria: Sequence[ColumnElement[bool]] = (),
        order_column: InstrumentedAttribute[Any] | None = None,
        id_column: InstrumentedAttribute[Any] | None = None,
        id_attr: str = "id",
        descending: bool = False,
    ) -> KeysetPage[ModelT]:
        """Fetch one deterministic keyset-paginated slice without OFFSET scans."""
        if limit < 1 or limit > 100:
            raise _cursor_error(f"Pagination limit must be in 1..100, got {limit}")

        resolved_id: InstrumentedAttribute[Any] | None = (
            id_column if id_column is not None else getattr(self.model, id_attr, None)
        )
        if resolved_id is None:
            raise _cursor_error(
                f"{self.model.__name__} lacks {id_attr!r}; pass id_column"
            )
        id_col = resolved_id
        sort_col = order_column if order_column is not None else id_col
        composite = sort_col is not id_col

        stmt = select(self.model).where(*criteria) if criteria else select(self.model)
        if cursor is not None:
            stmt = stmt.where(
                _keyset_predicate(cursor, sort_col, id_col, composite, descending)
            )

        order_exprs = (
            (sort_col.desc(), id_col.desc())
            if composite and descending
            else (sort_col.asc(), id_col.asc())
            if composite
            else (id_col.desc(),)
            if descending
            else (id_col.asc(),)
        )
        stmt = stmt.order_by(*order_exprs).limit(limit + 1)
        rows = list((await self.session.scalars(stmt)).all())
        has_more = len(rows) > limit
        page_items = rows[:limit]
        next_cursor = (
            _build_next_cursor(page_items[-1], sort_col, id_col, composite)
            if has_more and page_items
            else None
        )
        return KeysetPage(items=page_items, next_cursor=next_cursor, has_more=has_more)


def _keyset_predicate(
    cursor: str,
    sort_col: InstrumentedAttribute[Any],
    id_col: InstrumentedAttribute[Any],
    composite: bool,
    descending: bool,
) -> ColumnElement[bool]:
    parsed = decode_cursor(cursor)
    cid = parsed.get("id")
    if not isinstance(cid, str) or not cid:
        raise AppError(ErrorCode.VALIDATION_ERROR, "Invalid pagination cursor")
    if not composite:
        return id_col < cid if descending else id_col > cid
    kind, raw_k = parsed.get("t"), parsed.get("k")
    if not isinstance(kind, str):
        raise AppError(ErrorCode.VALIDATION_ERROR, "Invalid pagination cursor")
    key_val = _deserialize_cursor_value(kind, raw_k)
    if descending:
        return or_(sort_col < key_val, and_(sort_col == key_val, id_col < cid))
    return or_(sort_col > key_val, and_(sort_col == key_val, id_col > cid))


def _build_next_cursor(
    last: Any,
    sort_col: InstrumentedAttribute[Any],
    id_col: InstrumentedAttribute[Any],
    composite: bool,
) -> str:
    last_id = str(getattr(last, id_col.key))
    if not composite:
        return encode_cursor({"id": last_id})
    kind, val = _serialize_cursor_value(getattr(last, sort_col.key))
    return encode_cursor({"t": kind, "k": val, "id": last_id})


__all__ = [
    "BaseRepo",
    "KeysetPage",
    "ModelT",
    "cursor_rowcount",
    "decode_cursor",
    "encode_cursor",
    "ensure_utc",
    "is_postgresql",
]
