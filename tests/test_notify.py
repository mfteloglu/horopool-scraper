import json
import unittest
from unittest.mock import patch

from horopool_scraper.models import Watch
from horopool_scraper.notify import Notifier, TelegramConfig


class _DummyResponse:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class NotifyTests(unittest.TestCase):
    def test_telegram_notification_posts_to_bot_api(self) -> None:
        watch = Watch(
            url="https://www.horopool.com/saat/rolex-submariner-16610",
            listing_no=19593,
            title="Rolex Submariner 16610",
            price_usd=8500.0,
        )
        notifier = Notifier(
            telegram_config=TelegramConfig(
                bot_token="123:abc",
                chat_id="-100123456",
            )
        )

        captured: list[tuple[str, dict[str, object]]] = []

        def fake_urlopen(req, timeout=0):  # type: ignore[no-untyped-def]
            payload = json.loads(req.data.decode("utf-8"))
            captured.append((req.full_url, payload))
            return _DummyResponse()

        with patch("horopool_scraper.notify.urlopen", side_effect=fake_urlopen):
            notifier.notify_new_watches([watch])

        self.assertEqual(len(captured), 1)
        url, payload = captured[0]
        self.assertEqual(url, "https://api.telegram.org/bot123:abc/sendMessage")
        self.assertEqual(payload["chat_id"], "-100123456")
        self.assertIn("Rolex Submariner 16610", payload["text"])

    def test_telegram_message_chunks_when_too_long(self) -> None:
        watches = [
            Watch(
                url=f"https://www.horopool.com/saat/watch-{i}",
                listing_no=10000 + i,
                title=("Very long watch title " * 20) + str(i),
                price_usd=1000 + i,
            )
            for i in range(40)
        ]

        notifier = Notifier(
            telegram_config=TelegramConfig(bot_token="123:abc", chat_id="123")
        )
        chunks = notifier._build_telegram_messages(watches)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(chunk) <= 3800 for chunk in chunks))


if __name__ == "__main__":
    unittest.main()
