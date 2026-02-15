from __future__ import annotations

import html
import re
from urllib.parse import urljoin, urlparse, urlunparse


WS_RE = re.compile(r"\s+")


def normalize_space(value: str) -> str:
    return WS_RE.sub(" ", html.unescape(value or "")).strip()


def normalize_casefold(value: str | None) -> str:
    if not value:
        return ""
    return normalize_space(value).casefold()


def parse_price_to_float(raw_number: str) -> float | None:
    text = normalize_space(raw_number)
    if not text:
        return None

    comma_count = text.count(",")
    dot_count = text.count(".")

    normalized = text
    if comma_count and dot_count:
        # Turkish-style: 1.250,50
        if text.rfind(",") > text.rfind("."):
            normalized = text.replace(".", "").replace(",", ".")
        else:
            normalized = text.replace(",", "")
    elif dot_count > 1:
        normalized = text.replace(".", "")
    elif comma_count > 1:
        normalized = text.replace(",", "")
    elif comma_count == 1 and dot_count == 0:
        left, right = text.split(",")
        if len(right) <= 2:
            normalized = f"{left}.{right}"
        else:
            normalized = left + right
    elif dot_count == 1 and comma_count == 0:
        left, right = text.split(".")
        if len(right) > 2:
            normalized = left + right

    normalized = normalized.replace(" ", "")
    try:
        return float(normalized)
    except ValueError:
        return None


def canonicalize_url(base_url: str, maybe_relative: str) -> str:
    if not maybe_relative:
        return ""
    joined = urljoin(base_url, maybe_relative)
    parsed = urlparse(joined)
    path = parsed.path or "/"
    if path != "/" and path.endswith("/"):
        path = path[:-1]
    cleaned = parsed._replace(path=path, fragment="")
    return urlunparse(cleaned)


def unique_preserve_order(values: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        out.append(value)
    return out


def parse_boolish(value: str | None) -> bool | None:
    if value is None:
        return None
    v = normalize_casefold(value)
    if v in {"var", "evet", "yes", "true", "1", "mevcut"}:
        return True
    if v in {"yok", "hayir", "hayır", "no", "false", "0"}:
        return False
    return None


def parse_int(value: str | None) -> int | None:
    if not value:
        return None
    m = re.search(r"(19|20)\d{2}", value)
    if not m:
        return None
    return int(m.group(0))
