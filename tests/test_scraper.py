import unittest

from horopool_scraper.models import Watch, WatchSummary
from horopool_scraper.scraper import HoropoolScraper


class FakeScraper(HoropoolScraper):
    def discover_watch_summaries(self) -> tuple[list[WatchSummary], dict[str, list[str]]]:
        return (
            [
                WatchSummary(url="https://www.horopool.com/saat/watch-1", title="Watch 1"),
                WatchSummary(url="https://www.horopool.com/saat/watch-2", title="Watch 2"),
            ],
            {},
        )

    def _fetch_watch_detail(self, summary: WatchSummary) -> Watch:
        listing_no = 1 if summary.url.endswith("watch-1") else 2
        return Watch(
            url=summary.url,
            listing_no=listing_no,
            title=summary.title,
            price_usd=1000.0 + listing_no,
        )


class ScraperTests(unittest.TestCase):
    def test_progress_callback_is_reported(self) -> None:
        scraper = FakeScraper()
        progress_events: list[tuple[int, int]] = []

        result = scraper.scrape_watches(progress_callback=lambda done, total: progress_events.append((done, total)))

        self.assertEqual(result.scraped_count, 2)
        self.assertEqual(len(result.watches), 2)
        self.assertEqual(progress_events[0], (0, 2))
        self.assertEqual(progress_events[-1], (2, 2))


if __name__ == "__main__":
    unittest.main()
