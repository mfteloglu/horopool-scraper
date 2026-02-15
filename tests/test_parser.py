import pathlib
import unittest

from horopool_scraper.parser import parse_listing_page, parse_watch_detail


FIXTURE_DIR = pathlib.Path(__file__).resolve().parent / "fixtures"


class ParserTests(unittest.TestCase):
    def test_parse_listing_page(self) -> None:
        html = (FIXTURE_DIR / "listing_page.html").read_text(encoding="utf-8")
        page = parse_listing_page(html, base_url="https://www.horopool.com")

        self.assertEqual(len(page.summaries), 2)
        urls = {summary.url for summary in page.summaries}
        self.assertIn("https://www.horopool.com/saat/rolex-submariner-16610", urls)
        self.assertIn("https://www.horopool.com/saat/omega-speedmaster-professional", urls)

        by_url = {x.url: x for x in page.summaries}
        rolex = by_url["https://www.horopool.com/saat/rolex-submariner-16610"]
        self.assertEqual(rolex.title, "Rolex Submariner")
        self.assertEqual(rolex.price_usd, 8500.0)
        self.assertEqual(rolex.category, "Dalış Saatleri")

        self.assertEqual(page.pagination_urls, ["https://www.horopool.com/urunler?urun=saat&sayfa=2"])
        self.assertIn("brand", page.dashboard_filters)
        self.assertIn("Rolex", page.dashboard_filters["brand"])
        self.assertIn("Omega", page.dashboard_filters["brand"])

    def test_parse_watch_detail(self) -> None:
        html = (FIXTURE_DIR / "detail_page.html").read_text(encoding="utf-8")
        watch = parse_watch_detail(
            html,
            url="https://www.horopool.com/saat/rolex-submariner-16610",
            base_url="https://www.horopool.com",
        )

        self.assertEqual(watch.listing_no, 19593)
        self.assertEqual(watch.title, "Rolex Submariner 16610")
        self.assertEqual(watch.brand, "Rolex")
        self.assertEqual(watch.model, "Submariner 16610")
        self.assertEqual(watch.price_usd, 8500.0)
        self.assertIn("iyi kondisyondadır", watch.description or "")
        self.assertEqual(watch.features["Kasa Materyali"], "Çelik")
        self.assertEqual(watch.seller_code, "ABCD1234XYZ")
        self.assertEqual(watch.seller_join_year, 2023)
        self.assertEqual(watch.seller_stats["on_sale"], 12)
        self.assertEqual(len(watch.image_urls), 2)

    def test_reference_no_prefers_uppercase_reference_code_and_ignores_text_word(self) -> None:
        html = """
<!doctype html>
<html>
  <head>
    <meta property="og:title" content="Seiko Prospex Speedtimer Solar Chronograph SSC813P - Horopool" />
  </head>
  <body>
    <article>
      <p class="mb-3 text-uppercase fs-7 fw-light text-gray">SSC813P</p>
      <p>700 USD</p>
      <p>İLAN NO: 20089</p>
      <h3>Ürün Detay Bilgileri</h3>
      <p>Referans olmasi acisindan farkli ortamlarda cekilmis fotograflari da ekledim.</p>
      <h3>Ürün Özellikleri</h3>
      <table>
        <tr><td>Ürün</td><td>Saat</td></tr>
        <tr><td>Marka</td><td>SEIKO</td></tr>
        <tr><td>Model</td><td>Prospex</td></tr>
      </table>
    </article>
  </body>
</html>
"""
        watch = parse_watch_detail(
            html,
            url="https://www.horopool.com/saat/seiko-prospex-speedtimer-solar-chronograph",
            base_url="https://www.horopool.com",
        )
        self.assertEqual(watch.reference_no, "SSC813P")


if __name__ == "__main__":
    unittest.main()
