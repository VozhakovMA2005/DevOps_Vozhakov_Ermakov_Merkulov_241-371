"""Метрики HTTP и состояния AudFond в формате Prometheus."""

from collections.abc import Iterator

from fastapi import FastAPI, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)
from prometheus_client.core import GaugeMetricFamily
from prometheus_client.registry import Collector
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from app.db import get_engine
from app.models import Room


def usable_room_count() -> int:
    statement = select(func.count()).select_from(Room).where(Room.is_usable.is_(True))
    with get_engine().connect() as connection:
        return int(connection.scalar(statement) or 0)


class CatalogueMetrics(Collector):
    def collect(self) -> Iterator[GaugeMetricFamily]:
        try:
            count = usable_room_count()
        except SQLAlchemyError:
            yield GaugeMetricFamily(
                "audfond_database_ready", "Catalogue storage is reachable", value=0
            )
            return
        yield GaugeMetricFamily(
            "audfond_database_ready", "Catalogue storage is reachable", value=1
        )
        yield GaugeMetricFamily(
            "audfond_rooms_usable", "Rooms marked usable in the catalogue", value=count
        )


class ApplicationMetrics:
    def __init__(self, app: FastAPI) -> None:
        self.registry = CollectorRegistry()
        self.registry.register(CatalogueMetrics())
        Gauge(
            "audfond_application_up", "AudFond process is serving", registry=self.registry
        ).set(1)
        self.requests = Counter(
            "audfond_http_requests_total",
            "HTTP requests by method, route and status",
            ("method", "route", "status"),
            registry=self.registry,
        )
        self.duration = Histogram(
            "audfond_http_request_duration_seconds",
            "Time until HTTP response headers",
            ("route",),
            registry=self.registry,
        )
        app.add_api_route("/metrics", self.scrape, methods=["GET"], include_in_schema=False)

    def observe(self, method: str, route: str, status: int, elapsed: float) -> None:
        if route == "/metrics":
            return
        self.requests.labels(method, route, str(status)).inc()
        self.duration.labels(route).observe(elapsed)

    def scrape(self) -> Response:
        return Response(
            generate_latest(self.registry), headers={"Content-Type": CONTENT_TYPE_LATEST}
        )
