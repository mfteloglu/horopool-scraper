from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass(slots=True)
class WatchSummary:
    url: str
    title: str | None = None
    price_text: str | None = None
    price_usd: float | None = None
    category: str | None = None


@dataclass(slots=True)
class Watch:
    url: str
    listing_no: int | None = None
    title: str | None = None
    brand: str | None = None
    model: str | None = None
    reference_no: str | None = None
    price_text: str | None = None
    price_usd: float | None = None
    description: str | None = None
    category: str | None = None
    features: dict[str, str] = field(default_factory=dict)
    image_urls: list[str] = field(default_factory=list)
    seller_code: str | None = None
    seller_join_year: int | None = None
    seller_stats: dict[str, int] = field(default_factory=dict)
    scraped_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def watch_key(self) -> str:
        if self.listing_no is not None:
            return str(self.listing_no)
        return self.url


@dataclass(slots=True)
class WatchFilter:
    category: list[str] | None = None
    brand: list[str] | None = None
    case_material: list[str] | None = None
    bracelet_or_strap: list[str] | None = None
    production_year_min: int | None = None
    production_year_max: int | None = None
    condition: list[str] | None = None
    has_box: bool | None = None
    has_certificate: bool | None = None
    min_price_usd: float | None = None
    max_price_usd: float | None = None
    query: str | None = None
    sort: str = "newest"


@dataclass(slots=True)
class ScrapeResult:
    watches: list[Watch]
    dashboard_filters: dict[str, list[str]]
    scraped_count: int
    failed_urls: list[str] = field(default_factory=list)


@dataclass(slots=True)
class TrackResult:
    seen_total: int
    new_watches: list[Watch]
    seen_at: str
