from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Callable

from .filters import apply_watch_filters
from .http import HttpClient
from .models import ScrapeResult, Watch, WatchFilter, WatchSummary
from .parser import parse_listing_page, parse_watch_detail


@dataclass(slots=True)
class HoropoolScraper:
    base_url: str = "https://www.horopool.com"
    max_pages: int = 20
    workers: int = 8
    timeout: float = 25.0
    retries: int = 3
    verify_tls: bool = True
    ca_bundle: str | None = None
    client: HttpClient = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.client = HttpClient(
            base_url=self.base_url,
            timeout=self.timeout,
            retries=self.retries,
            verify_tls=self.verify_tls,
            ca_bundle=self.ca_bundle,
        )

    def fetch_dashboard_filters(self) -> dict[str, list[str]]:
        html = self.client.get_text("/urunler/", params={"urun": "saat"})
        parsed = parse_listing_page(html, self.base_url)
        return parsed.dashboard_filters

    @staticmethod
    def _merge_summary(existing: WatchSummary | None, incoming: WatchSummary) -> WatchSummary:
        if existing is None:
            return incoming

        if not existing.title and incoming.title:
            existing.title = incoming.title
        if existing.price_usd is None and incoming.price_usd is not None:
            existing.price_usd = incoming.price_usd
            existing.price_text = incoming.price_text
        if not existing.category and incoming.category:
            existing.category = incoming.category
        return existing

    @staticmethod
    def _fill_watch_from_summary(watch: Watch, summary: WatchSummary) -> Watch:
        if not watch.title and summary.title:
            watch.title = summary.title
        if watch.price_usd is None and summary.price_usd is not None:
            watch.price_usd = summary.price_usd
            watch.price_text = summary.price_text
        if not watch.category and summary.category:
            watch.category = summary.category
        return watch

    def discover_watch_summaries(self) -> tuple[list[WatchSummary], dict[str, list[str]]]:
        queue: list[str] = [self.client.build_url("/urunler/", {"urun": "saat"})]
        visited: set[str] = set()
        all_summaries: dict[str, WatchSummary] = {}
        combined_filters: dict[str, list[str]] = {}

        while queue and len(visited) < self.max_pages:
            current = queue.pop(0)
            if current in visited:
                continue
            visited.add(current)

            html = self.client.get_text(current)
            page = parse_listing_page(html, self.base_url)

            for summary in page.summaries:
                all_summaries[summary.url] = self._merge_summary(
                    existing=all_summaries.get(summary.url),
                    incoming=summary,
                )

            for key, values in page.dashboard_filters.items():
                seen = set(combined_filters.get(key, []))
                for value in values:
                    if value in seen:
                        continue
                    combined_filters.setdefault(key, []).append(value)
                    seen.add(value)

            for next_url in page.pagination_urls:
                if next_url not in visited and next_url not in queue:
                    queue.append(next_url)

        return list(all_summaries.values()), combined_filters

    def scrape_watches(
        self,
        filters: WatchFilter | None = None,
        progress_callback: Callable[[int, int], None] | None = None,
    ) -> ScrapeResult:
        summaries, dashboard_filters = self.discover_watch_summaries()
        total = len(summaries)
        if progress_callback:
            progress_callback(0, total)

        watches: list[Watch] = []
        failed_urls: list[str] = []
        completed = 0

        with ThreadPoolExecutor(max_workers=max(1, self.workers)) as executor:
            future_map = {
                executor.submit(self._fetch_watch_detail, summary): summary.url for summary in summaries
            }
            for future in as_completed(future_map):
                summary_url = future_map[future]
                try:
                    watch = future.result()
                    watches.append(watch)
                except Exception:
                    failed_urls.append(summary_url)
                completed += 1
                if progress_callback:
                    progress_callback(completed, total)

        filtered = apply_watch_filters(watches, filters)

        return ScrapeResult(
            watches=filtered,
            dashboard_filters=dashboard_filters,
            scraped_count=len(watches),
            failed_urls=failed_urls,
        )

    def _fetch_watch_detail(self, summary: WatchSummary) -> Watch:
        html = self.client.get_text(summary.url)
        watch = parse_watch_detail(html, summary.url, self.base_url)
        return self._fill_watch_from_summary(watch, summary)
