"""Collector registry."""

from __future__ import annotations

from smra.collectors.base import Collector, RawResult
from smra.collectors.live import LiveCollector
from smra.collectors.mock import MockCollector


def get_collector(provider: str = "mock", **kwargs) -> Collector:
    if provider == "live":
        return LiveCollector(**kwargs)
    return MockCollector(**kwargs)


__all__ = ["Collector", "RawResult", "MockCollector", "LiveCollector", "get_collector"]
