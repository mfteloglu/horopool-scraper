import argparse
import os
import unittest
from unittest.mock import patch

from horopool_scraper.cli import _make_notifier


def _base_namespace() -> argparse.Namespace:
    return argparse.Namespace(
        webhook_url=None,
        email_to=None,
        email_from=None,
        smtp_host=None,
        smtp_port=587,
        smtp_user=None,
        smtp_password=None,
        no_starttls=False,
        telegram_bot_token=None,
        telegram_chat_id=None,
        telegram_enable_preview=False,
    )


class CliNotifierTests(unittest.TestCase):
    def test_make_notifier_uses_env_webhook(self) -> None:
        args = _base_namespace()
        with patch.dict(os.environ, {"HOROPOOL_WEBHOOK_URL": "https://example.com/hook"}, clear=False):
            notifier = _make_notifier(args)
        assert notifier is not None
        self.assertEqual(notifier.webhook_url, "https://example.com/hook")

    def test_make_notifier_uses_env_email_config(self) -> None:
        args = _base_namespace()
        env = {
            "HOROPOOL_EMAIL_TO": "to@example.com",
            "HOROPOOL_EMAIL_FROM": "from@example.com",
            "HOROPOOL_SMTP_HOST": "smtp.example.com",
            "HOROPOOL_SMTP_USER": "user1",
            "HOROPOOL_SMTP_PASSWORD": "pass1",
        }
        with patch.dict(os.environ, env, clear=False):
            notifier = _make_notifier(args)

        assert notifier is not None
        assert notifier.email_config is not None
        self.assertEqual(notifier.email_config.to_email, "to@example.com")
        self.assertEqual(notifier.email_config.smtp_host, "smtp.example.com")

    def test_make_notifier_errors_for_partial_email_config(self) -> None:
        args = _base_namespace()
        env = {
            "HOROPOOL_EMAIL_TO": "to@example.com",
            "HOROPOOL_EMAIL_FROM": "from@example.com",
        }
        with patch.dict(os.environ, env, clear=False):
            with self.assertRaises(ValueError):
                _make_notifier(args)


if __name__ == "__main__":
    unittest.main()
