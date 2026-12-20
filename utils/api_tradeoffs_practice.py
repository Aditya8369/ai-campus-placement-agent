"""API design trade-off exercise data and lookup helpers."""

from __future__ import annotations

from typing import Dict, List

API_STYLES: Dict[str, Dict[str, str]] = {
    "rest": {"best_for": "Cacheable resource-oriented public APIs", "tradeoff": "Possible over- or under-fetching."},
    "graphql": {"best_for": "Flexible client-driven queries across nested graphs", "tradeoff": "Harder HTTP caching and query-cost control."},
    "grpc": {"best_for": "Low-latency strongly typed internal microservices", "tradeoff": "Requires HTTP/2 and protobuf tooling."},
}


def get_api_tradeoff(style: str) -> Dict[str, str]:
    key = (style or "").strip().lower()
    if key not in API_STYLES:
        raise ValueError(f"Unknown API style: {style}")
    return dict(API_STYLES[key])


def list_api_styles() -> List[str]:
    return sorted(API_STYLES.keys())
