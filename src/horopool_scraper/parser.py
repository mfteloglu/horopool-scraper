from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urlparse

from .models import Watch, WatchSummary
from .utils import canonicalize_url, normalize_space, parse_price_to_float, unique_preserve_order

WATCH_URL_RE = re.compile(r"^https?://[^/]+/saat/[^/?#]+$")
PAGE_PARAM_RE = re.compile(r"[?&](?:sayfa|page|paged|p)=\d+", flags=re.IGNORECASE)
PAGE_PATH_RE = re.compile(r"/page/\d+/?", flags=re.IGNORECASE)
PRICE_RE = re.compile(r"(\d{1,3}(?:[.,]\d{3})*(?:[.,]\d+)?)\s*USD", flags=re.IGNORECASE)
LISTING_NO_RE = re.compile(r"İLAN\s*NO[:\s]*([0-9]{2,})", flags=re.IGNORECASE)
SELLER_CODE_YEAR_RE = re.compile(r"\b([A-Z0-9]{8,})\s+((?:19|20)\d{2})\b")
REFERENCE_CLASS_P_RE = re.compile(
    r'<p[^>]*class=["\'][^"\']*text-uppercase[^"\']*["\'][^>]*>\s*([^<]{2,50})\s*</p>',
    flags=re.IGNORECASE,
)
REFERENCE_LABEL_RE = re.compile(
    r"(?:Ref(?:erans)?(?:\s*No)?|Reference)\s*[:#-]?\s*([A-Za-z0-9\-/.]+)",
    flags=re.IGNORECASE,
)
REFERENCE_TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-/.]{1,29}")

KNOWN_CATEGORIES = [
    "Dalış Saatleri",
    "Klasik Saatler",
    "Limitli Saatler",
    "Özel Teklifler",
    "Koleksiyon Parçaları",
    "En Çok Görüntülenen",
    "Popüler Saatler",
]

FILTER_HEADINGS = {
    "Kategori": "category",
    "Marka": "brand",
    "Kasa Materyali": "case_material",
    "Bilezik/Kayış": "bracelet_or_strap",
    "Üretim Yılı": "production_year",
    "Kondisyon": "condition",
    "Kutu": "box",
    "Sertifika": "certificate",
}

FILTER_STOP_WORDS = {
    "Filtrele",
    "Fiyat",
    "Satın Alım",
    "Sıralama",
    "Sıfırla",
    "Ürünler",
    "Satıştaki Ürünler",
    "Toplam Sonuç",
}

FEATURE_KEYS = [
    "Ürün",
    "Marka",
    "Model",
    "Mekanizma",
    "Çap",
    "Kasa Materyali",
    "Bilezik/Kayış",
    "Yıl",
    "Kondisyon",
    "Kutu",
    "Sertifika",
]


@dataclass(slots=True)
class ParsedHTML:
    lines: list[str]
    links: list[tuple[str, str]]
    images: list[str]
    meta: dict[str, str]


@dataclass(slots=True)
class ListingPage:
    summaries: list[WatchSummary] = field(default_factory=list)
    pagination_urls: list[str] = field(default_factory=list)
    dashboard_filters: dict[str, list[str]] = field(default_factory=dict)


class SimpleHTMLExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._text_parts: list[str] = []
        self._links: list[tuple[str, str]] = []
        self._images: list[str] = []
        self._meta: dict[str, str] = {}
        self._current_href: str | None = None
        self._current_link_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_map = {k.lower(): v or "" for k, v in attrs}
        t = tag.lower()

        if t in {"script", "style", "noscript"}:
            self._skip_depth += 1
            return

        if self._skip_depth:
            return

        if t in {"p", "div", "li", "tr", "td", "th", "br", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article"}:
            self._text_parts.append("\n")

        if t == "a":
            self._current_href = attrs_map.get("href", "")
            self._current_link_text = []
        elif t == "img":
            src = attrs_map.get("src", "")
            if src:
                self._images.append(src)
        elif t == "meta":
            meta_key = attrs_map.get("property") or attrs_map.get("name")
            content = attrs_map.get("content", "")
            if meta_key and content:
                self._meta[meta_key.strip().lower()] = normalize_space(content)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in {"script", "style", "noscript"} and self._skip_depth:
            self._skip_depth -= 1
            return

        if self._skip_depth:
            return

        if t == "a":
            if self._current_href:
                link_text = normalize_space(" ".join(self._current_link_text))
                self._links.append((self._current_href, link_text))
            self._current_href = None
            self._current_link_text = []

        if t in {"p", "div", "li", "tr", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article"}:
            self._text_parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        self._text_parts.append(data)
        if self._current_href is not None:
            self._current_link_text.append(data)

    def as_parsed(self) -> ParsedHTML:
        joined = "".join(self._text_parts)
        lines = [normalize_space(x) for x in joined.splitlines()]
        lines = [x for x in lines if x]
        return ParsedHTML(
            lines=lines,
            links=self._links,
            images=self._images,
            meta=self._meta,
        )


def extract_parsed_html(html: str) -> ParsedHTML:
    parser = SimpleHTMLExtractor()
    parser.feed(html)
    return parser.as_parsed()


def is_watch_url(url: str) -> bool:
    return bool(WATCH_URL_RE.match(url))


def _watch_slug_to_title(url: str) -> str:
    slug = urlparse(url).path.rsplit("/", 1)[-1]
    return normalize_space(slug.replace("-", " ")).title()


def _extract_category_from_text(text: str) -> str | None:
    for category in KNOWN_CATEGORIES:
        if category.casefold() in text.casefold():
            return category
    return None


def _parse_summary_from_text(url: str, text: str) -> WatchSummary:
    clean = normalize_space(text)
    category = _extract_category_from_text(clean)

    price_text = None
    price_usd = None
    m = PRICE_RE.search(clean)
    if m:
        price_text = normalize_space(m.group(0).upper())
        price_usd = parse_price_to_float(m.group(1))
        clean = normalize_space(clean.replace(m.group(0), " "))

    if category:
        clean = normalize_space(clean.replace(category, " "))

    title = clean or _watch_slug_to_title(url)
    return WatchSummary(
        url=url,
        title=title,
        price_text=price_text,
        price_usd=price_usd,
        category=category,
    )


def _is_pagination_listing_link(url: str) -> bool:
    parsed = urlparse(url)
    if "/urunler" not in parsed.path:
        return False
    if "urun=saat" not in (parsed.query or ""):
        return False
    if PAGE_PARAM_RE.search("?" + parsed.query):
        return True
    if PAGE_PATH_RE.search(parsed.path):
        return True
    return False


def parse_dashboard_filters(lines: list[str]) -> dict[str, list[str]]:
    heading_positions: list[tuple[int, str, str]] = []
    for i, line in enumerate(lines):
        for heading, key in FILTER_HEADINGS.items():
            if line == heading:
                heading_positions.append((i, heading, key))
                break

    heading_positions.sort(key=lambda x: x[0])
    out: dict[str, list[str]] = {k: [] for k in FILTER_HEADINGS.values()}

    for idx, (_pos, _heading, key) in enumerate(heading_positions):
        start = heading_positions[idx][0] + 1
        end = heading_positions[idx + 1][0] if idx + 1 < len(heading_positions) else len(lines)

        values: list[str] = []
        for line in lines[start:end]:
            if line in FILTER_STOP_WORDS:
                break
            if line in FILTER_HEADINGS:
                break
            if line.isdigit():
                continue
            if len(line) > 70:
                continue
            if line in KNOWN_CATEGORIES and key != "category":
                continue
            values.append(line)

        out[key] = unique_preserve_order(values)

    # remove empty sections to avoid noisy output
    out = {k: v for k, v in out.items() if v}
    return out


def parse_listing_page(html: str, base_url: str) -> ListingPage:
    parsed = extract_parsed_html(html)

    summaries_by_url: dict[str, WatchSummary] = {}
    pagination_urls: list[str] = []

    for href, anchor_text in parsed.links:
        url = canonicalize_url(base_url, href)
        if not url:
            continue

        if is_watch_url(url):
            summary = _parse_summary_from_text(url, anchor_text)
            existing = summaries_by_url.get(url)
            if existing is None:
                summaries_by_url[url] = summary
            else:
                if not existing.title and summary.title:
                    existing.title = summary.title
                if existing.price_usd is None and summary.price_usd is not None:
                    existing.price_usd = summary.price_usd
                    existing.price_text = summary.price_text
                if not existing.category and summary.category:
                    existing.category = summary.category
            continue

        if _is_pagination_listing_link(url):
            pagination_urls.append(url)

    return ListingPage(
        summaries=list(summaries_by_url.values()),
        pagination_urls=unique_preserve_order(pagination_urls),
        dashboard_filters=parse_dashboard_filters(parsed.lines),
    )


def _extract_price(lines: list[str]) -> tuple[str | None, float | None]:
    for line in lines[:60]:
        m = PRICE_RE.search(line)
        if not m:
            continue
        text = normalize_space(m.group(0).upper())
        value = parse_price_to_float(m.group(1))
        return text, value
    return None, None


def _extract_listing_no(full_text: str) -> int | None:
    m = LISTING_NO_RE.search(full_text)
    if not m:
        return None
    try:
        return int(m.group(1))
    except ValueError:
        return None


def _extract_features(lines: list[str]) -> dict[str, str]:
    features: dict[str, str] = {}
    i = 0
    while i < len(lines):
        line = lines[i]
        matched = False
        for key in FEATURE_KEYS:
            if line == key and i + 1 < len(lines):
                features[key] = lines[i + 1]
                i += 2
                matched = True
                break
            prefix = f"{key} "
            if line.startswith(prefix):
                features[key] = normalize_space(line[len(prefix) :])
                i += 1
                matched = True
                break
        if not matched:
            i += 1
    return features


def _extract_description(lines: list[str]) -> str | None:
    try:
        start = lines.index("Ürün Detay Bilgileri") + 1
    except ValueError:
        return None

    stop_markers = {
        "Yardım",
        "Ürün Özellikleri",
        "Satıcı Bilgileri",
        "İletişim Bilgileri",
        "Benzer Ürünler",
    }

    out: list[str] = []
    for line in lines[start:]:
        if line in stop_markers:
            break
        if line == "Ürün Detay Bilgileri":
            continue
        out.append(line)

    text = normalize_space(" ".join(out))
    if not text:
        return None
    return text


def _extract_title(parsed: ParsedHTML, features: dict[str, str], lines: list[str]) -> str | None:
    meta_title = parsed.meta.get("og:title") or parsed.meta.get("twitter:title")
    if meta_title:
        # Usually "<title> - Horopool"
        cleaned = normalize_space(meta_title.replace("- Horopool", ""))
        if cleaned:
            return cleaned

    if features.get("Marka") and features.get("Model"):
        return normalize_space(f"{features['Marka']} {features['Model']}")

    for line in lines[:12]:
        if "USD" in line:
            continue
        if len(line) >= 6 and not line.isupper():
            return line
    return None


def _extract_brand(features: dict[str, str], lines: list[str]) -> str | None:
    if features.get("Marka"):
        return features["Marka"]
    for line in lines[:8]:
        if line.isupper() and 2 <= len(line) <= 30:
            return line
    return None


def _looks_like_reference_code(value: str) -> bool:
    candidate = normalize_space(value).strip(":#-")
    if not candidate or " " in candidate:
        return False
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9\-/.]{1,29}", candidate):
        return False

    has_alpha = any(ch.isalpha() for ch in candidate)
    has_digit = any(ch.isdigit() for ch in candidate)
    if not has_digit:
        return False

    if has_alpha:
        if candidate.islower():
            return False
        return True

    # Pure numeric references exist; avoid year-like false positives.
    if not candidate.isdigit():
        return False
    if len(candidate) < 5:
        return False
    numeric = int(candidate)
    if 1900 <= numeric <= 2100:
        return False
    return True


def _extract_reference_no(html: str, lines: list[str], title: str | None) -> str | None:
    # Horopool often stores reference codes in a text-uppercase <p> element.
    for match in REFERENCE_CLASS_P_RE.finditer(html):
        candidate = normalize_space(match.group(1))
        if _looks_like_reference_code(candidate):
            return candidate

    for line in lines:
        m = REFERENCE_LABEL_RE.search(line)
        if not m:
            continue
        candidate = normalize_space(m.group(1))
        if _looks_like_reference_code(candidate):
            return candidate

    # Fallback: extract from title, preferring trailing token candidates.
    if title:
        for token in reversed(REFERENCE_TOKEN_RE.findall(title)):
            if _looks_like_reference_code(token):
                return normalize_space(token)

    return None


def _extract_seller(lines: list[str]) -> tuple[str | None, int | None, dict[str, int]]:
    joined = "\n".join(lines)
    code = None
    year = None
    m = SELLER_CODE_YEAR_RE.search(joined)
    if m:
        code = m.group(1)
        year = int(m.group(2))

    labels = {
        "Satıştaki Ürünler": "on_sale",
        "Satılan Ürünler": "sold",
        "Alınan Ürünler": "bought",
    }
    stats: dict[str, int] = {}

    for i, line in enumerate(lines):
        for label, key in labels.items():
            if line == label:
                if i + 1 < len(lines) and lines[i + 1].isdigit():
                    stats[key] = int(lines[i + 1])
                continue
            if line.startswith(label):
                m_num = re.search(r"(\d+)", line)
                if m_num:
                    stats[key] = int(m_num.group(1))

    return code, year, stats


def _extract_images(base_url: str, image_urls: list[str]) -> list[str]:
    out: list[str] = []
    for raw in image_urls:
        full = canonicalize_url(base_url, raw)
        if not full:
            continue
        lowered = full.lower()
        if "/wp-content/" not in lowered:
            continue
        if not lowered.endswith((".jpg", ".jpeg", ".png", ".webp", ".avif")):
            continue
        out.append(full)
    return unique_preserve_order(out)


def parse_watch_detail(html: str, url: str, base_url: str) -> Watch:
    parsed = extract_parsed_html(html)
    lines = parsed.lines
    full_text = "\n".join(lines)

    features = _extract_features(lines)
    listing_no = _extract_listing_no(full_text)
    price_text, price_usd = _extract_price(lines)
    description = _extract_description(lines)
    title = _extract_title(parsed, features, lines)
    brand = _extract_brand(features, lines)
    reference_no = _extract_reference_no(html, lines, title)

    seller_code, seller_join_year, seller_stats = _extract_seller(lines)

    category = None
    for line in lines:
        if line in KNOWN_CATEGORIES:
            category = line
            break

    return Watch(
        url=url,
        listing_no=listing_no,
        title=title,
        brand=brand,
        model=features.get("Model"),
        reference_no=reference_no,
        price_text=price_text,
        price_usd=price_usd,
        description=description,
        category=category,
        features=features,
        image_urls=_extract_images(base_url, parsed.images),
        seller_code=seller_code,
        seller_join_year=seller_join_year,
        seller_stats=seller_stats,
    )
