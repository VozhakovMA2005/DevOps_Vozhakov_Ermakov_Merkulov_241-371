"""Идентификатор запроса, общий для ответа и записи в журнале (ТЗ 4.1.6)."""

from __future__ import annotations

import uuid
from contextvars import ContextVar
from re import fullmatch

_request_id: ContextVar[str] = ContextVar("request_id", default="-")


def new_request_id() -> str:
    return uuid.uuid4().hex


def request_id_from_header(value: str) -> str:
    return value if fullmatch(r"[0-9a-f]{32}", value) else new_request_id()


def set_request_id(value: str) -> None:
    _request_id.set(value)


def get_request_id() -> str:
    return _request_id.get()
