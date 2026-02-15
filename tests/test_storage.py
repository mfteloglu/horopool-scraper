import pathlib
import tempfile
import unittest

from horopool_scraper.models import Watch
from horopool_scraper.storage import WatchStore


class StorageTests(unittest.TestCase):
    def test_mark_seen_returns_only_new_watches(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = pathlib.Path(tmp_dir) / "state.db"
            store = WatchStore(str(db_path))

            watch_a = Watch(
                url="https://www.horopool.com/saat/rolex-submariner-16610",
                listing_no=19593,
                title="Rolex Submariner",
                price_usd=8500.0,
            )
            watch_b = Watch(
                url="https://www.horopool.com/saat/omega-speedmaster-professional",
                listing_no=19594,
                title="Omega Speedmaster",
                price_usd=4200.0,
            )

            first_new = store.mark_seen([watch_a], seen_at="2026-02-14T12:00:00+00:00")
            self.assertEqual([w.watch_key for w in first_new], ["19593"])

            second_new = store.mark_seen([watch_a, watch_b], seen_at="2026-02-14T12:10:00+00:00")
            self.assertEqual([w.watch_key for w in second_new], ["19594"])


if __name__ == "__main__":
    unittest.main()
