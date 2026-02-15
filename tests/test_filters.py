import unittest

from horopool_scraper.filters import apply_watch_filters
from horopool_scraper.models import Watch, WatchFilter


class FilterTests(unittest.TestCase):
    def _sample_watches(self) -> list[Watch]:
        return [
            Watch(
                url="https://www.horopool.com/saat/rolex-submariner-16610",
                listing_no=200,
                title="Rolex Submariner 16610",
                brand="Rolex",
                price_usd=8500.0,
                category="Dalış Saatleri",
                features={
                    "Kasa Materyali": "Çelik",
                    "Bilezik/Kayış": "Çelik",
                    "Kondisyon": "İkinci El",
                    "Kutu": "Var",
                    "Sertifika": "Var",
                    "Yıl": "2006",
                },
            ),
            Watch(
                url="https://www.horopool.com/saat/omega-speedmaster-professional",
                listing_no=150,
                title="Omega Speedmaster Professional",
                brand="Omega",
                price_usd=4200.0,
                category="Klasik Saatler",
                features={
                    "Kasa Materyali": "Çelik",
                    "Bilezik/Kayış": "Deri",
                    "Kondisyon": "İkinci El",
                    "Kutu": "Yok",
                    "Sertifika": "Yok",
                    "Yıl": "1999",
                },
            ),
        ]

    def test_brand_and_box_filter(self) -> None:
        watches = self._sample_watches()
        filtered = apply_watch_filters(
            watches,
            WatchFilter(
                brand=["Rolex"],
                has_box=True,
                sort="newest",
            ),
        )
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0].brand, "Rolex")

    def test_price_sort_desc(self) -> None:
        watches = self._sample_watches()
        filtered = apply_watch_filters(
            watches,
            WatchFilter(sort="price_desc"),
        )
        self.assertEqual([w.brand for w in filtered], ["Rolex", "Omega"])

    def test_year_range(self) -> None:
        watches = self._sample_watches()
        filtered = apply_watch_filters(
            watches,
            WatchFilter(production_year_min=2000, production_year_max=2010),
        )
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0].brand, "Rolex")


if __name__ == "__main__":
    unittest.main()
