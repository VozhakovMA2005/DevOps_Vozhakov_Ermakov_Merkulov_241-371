"""Структурированный журнал — ТЗ 4.5 «Наблюдаемость».

Каждая запись: время, уровень, тип события, адрес операции, результат и
идентификатор запроса. Пароли, токены и прочие секреты в журнал не пишутся:
тела запросов не логируются вообще, а поле password в схемах помечено как
секретное.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime

from app.context import get_request_id

_EVENTS = {
    "startup": "AudFond запущен",
    "shutdown": "AudFond остановлен",
    "request": "HTTP-запрос",
    "request_failed": "Необработанное исключение",
    "readiness_failed": "Проверка готовности не пройдена",
    "login_ok": "Вход выполнен",
    "login_failed": "Отказ во входе",
    "login_blocked": "Вход заблокирован",
    "login_locked": "Учётная запись временно заблокирована",
    "account_disabled": "Вход заблокированной учётной записи",
    "user_created": "Создан пользователь",
    "runtime": "Сообщение среды выполнения",
}

_EVENT_FIELDS = {
    "startup": ("version",),
    "request": ("method", "path", "status", "result", "duration_ms"),
    "request_failed": ("error_type",),
    "readiness_failed": ("component", "reason"),
    "login_ok": ("user_id",),
    "login_failed": ("user_id", "reason"),
    "login_blocked": ("user_id",),
    "login_locked": ("user_id",),
    "account_disabled": ("user_id",),
    "user_created": ("user_id",),
}


def event_payload(record: logging.LogRecord) -> dict[str, object]:
    event = record.__dict__.get("event", "runtime")
    if not isinstance(event, str) or event not in _EVENTS:
        event = "runtime"
    payload: dict[str, object] = {
        "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
        "level": record.levelname,
        "logger": record.name,
        "event": event,
        "message": _EVENTS[event],
        "request_id": get_request_id(),
        "path": None,
        "result": "error" if record.levelno >= logging.WARNING else "success",
    }
    # Сообщения библиотек, traceback, заголовки и произвольные extra могут содержать секреты.
    for field in _EVENT_FIELDS.get(event, ()):
        if field in record.__dict__:
            payload[field] = record.__dict__[field]
    return payload


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(event_payload(record), ensure_ascii=False)


class TextFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        data = event_payload(record)
        return (
            f"{data['ts']} {data['level']} {data['logger']}: {data['message']} "
            f"[{data['event']} {data['path']} {data['result']} {data['request_id']}]"
        )


def configure_logging(level: str, log_format: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter() if log_format == "json" else TextFormatter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)

    # uvicorn ведёт свой журнал доступа в своём формате — выключаем,
    # чтобы в выводе был один формат, а не два
    logging.getLogger("uvicorn.access").disabled = True
    logging.getLogger("uvicorn.error").handlers.clear()
    logging.getLogger("uvicorn.error").propagate = True
