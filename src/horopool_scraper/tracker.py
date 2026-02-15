from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable

from .models import TrackResult, WatchFilter, utc_now_iso
from .notify import Notifier
from .scraper import HoropoolScraper
from .storage import WatchStore


@dataclass(slots=True)
class WatchTracker:
    scraper: HoropoolScraper
    store: WatchStore
    notifier: Notifier | None = None

    def run_once(
        self,
        filters: WatchFilter | None = None,
        progress_callback: Callable[[int, int], None] | None = None,
    ) -> TrackResult:
        scrape_result = self.scraper.scrape_watches(filters=filters, progress_callback=progress_callback)
        seen_at = utc_now_iso()
        new_watches = self.store.mark_seen(scrape_result.watches, seen_at=seen_at)

        if self.notifier:
            self.notifier.notify_new_watches(new_watches)

        return TrackResult(
            seen_total=len(scrape_result.watches),
            new_watches=new_watches,
            seen_at=seen_at,
        )

    def run_forever(
        self,
        interval_seconds: int,
        filters: WatchFilter | None = None,
        progress_callback: Callable[[int, int], None] | None = None,
    ) -> None:
        while True:
            self.run_once(filters=filters, progress_callback=progress_callback)
            time.sleep(max(1, interval_seconds))
