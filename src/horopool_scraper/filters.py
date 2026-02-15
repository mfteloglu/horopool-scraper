from __future__ import annotations

from .models import Watch, WatchFilter
from .utils import normalize_casefold, parse_boolish, parse_int


def _matches_any(value: str | None, options: list[str] | None) -> bool:
    if not options:
        return True
    normalized_value = normalize_casefold(value)
    if not normalized_value:
        return False
    normalized_options = {normalize_casefold(x) for x in options if x}
    return normalized_value in normalized_options


def _contains_any(value: str | None, options: list[str] | None) -> bool:
    if not options:
        return True
    normalized_value = normalize_casefold(value)
    if not normalized_value:
        return False
    normalized_options = [normalize_casefold(x) for x in options if x]
    return any(opt in normalized_value for opt in normalized_options)


def _matches_query(watch: Watch, query: str | None) -> bool:
    if not query:
        return True
    q = normalize_casefold(query)
    haystack = " ".join(
        [
            watch.title or "",
            watch.brand or "",
            watch.model or "",
            watch.reference_no or "",
            watch.description or "",
        ]
    )
    return q in normalize_casefold(haystack)


def apply_watch_filters(watches: list[Watch], filters: WatchFilter | None) -> list[Watch]:
    if filters is None:
        return watches

    out: list[Watch] = []
    for watch in watches:
        if not _contains_any(watch.category, filters.category):
            continue

        brand_value = watch.brand or watch.features.get("Marka")
        if not _contains_any(brand_value, filters.brand):
            continue

        case_value = watch.features.get("Kasa Materyali")
        if not _contains_any(case_value, filters.case_material):
            continue

        strap_value = watch.features.get("Bilezik/Kayış")
        if not _contains_any(strap_value, filters.bracelet_or_strap):
            continue

        condition_value = watch.features.get("Kondisyon")
        if not _contains_any(condition_value, filters.condition):
            continue

        if filters.has_box is not None:
            box_value = parse_boolish(watch.features.get("Kutu"))
            if box_value is None or box_value != filters.has_box:
                continue

        if filters.has_certificate is not None:
            cert_value = parse_boolish(watch.features.get("Sertifika"))
            if cert_value is None or cert_value != filters.has_certificate:
                continue

        watch_year = parse_int(watch.features.get("Yıl"))
        if filters.production_year_min is not None:
            if watch_year is None or watch_year < filters.production_year_min:
                continue

        if filters.production_year_max is not None:
            if watch_year is None or watch_year > filters.production_year_max:
                continue

        if filters.min_price_usd is not None:
            if watch.price_usd is None or watch.price_usd < filters.min_price_usd:
                continue

        if filters.max_price_usd is not None:
            if watch.price_usd is None or watch.price_usd > filters.max_price_usd:
                continue

        if not _matches_query(watch, filters.query):
            continue

        out.append(watch)

    return _sort_watches(out, filters.sort)


def _sort_watches(watches: list[Watch], sort: str) -> list[Watch]:
    if sort == "price_asc":
        return sorted(watches, key=lambda w: (w.price_usd is None, w.price_usd or float("inf"), -(w.listing_no or 0)))
    if sort == "price_desc":
        return sorted(watches, key=lambda w: (w.price_usd is None, -(w.price_usd or 0.0), -(w.listing_no or 0)))
    # newest default
    return sorted(watches, key=lambda w: (w.listing_no is None, -(w.listing_no or 0), w.url))
