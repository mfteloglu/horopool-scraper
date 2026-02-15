from __future__ import annotations

import json
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from urllib.request import Request, urlopen

from .models import Watch


@dataclass(slots=True)
class EmailConfig:
    smtp_host: str
    smtp_port: int
    smtp_user: str | None
    smtp_password: str | None
    from_email: str
    to_email: str
    use_starttls: bool = True


@dataclass(slots=True)
class TelegramConfig:
    bot_token: str
    chat_id: str
    disable_web_page_preview: bool = True


@dataclass(slots=True)
class Notifier:
    webhook_url: str | None = None
    email_config: EmailConfig | None = None
    telegram_config: TelegramConfig | None = None

    def notify_new_watches(self, new_watches: list[Watch]) -> None:
        if not new_watches:
            return

        if self.webhook_url:
            self._send_webhook(new_watches)

        if self.email_config:
            self._send_email(new_watches)

        if self.telegram_config:
            self._send_telegram(new_watches)

    @staticmethod
    def _watch_price_text(watch: Watch) -> str:
        if watch.price_text:
            return watch.price_text
        if watch.price_usd is not None:
            return f"{watch.price_usd} USD"
        return "N/A"

    @staticmethod
    def _post_json(url: str, payload: dict[str, object]) -> None:
        req = Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req, timeout=20):
            pass

    def _send_webhook(self, new_watches: list[Watch]) -> None:
        assert self.webhook_url
        payload = {
            "event": "new_horopool_watches",
            "count": len(new_watches),
            "items": [
                {
                    "listing_no": watch.listing_no,
                    "title": watch.title,
                    "price_usd": watch.price_usd,
                    "url": watch.url,
                }
                for watch in new_watches
            ],
        }
        self._post_json(self.webhook_url, payload)

    def _send_email(self, new_watches: list[Watch]) -> None:
        assert self.email_config
        cfg = self.email_config

        message = EmailMessage()
        message["From"] = cfg.from_email
        message["To"] = cfg.to_email
        message["Subject"] = f"Horopool: {len(new_watches)} new watch(es)"

        lines = ["New watches detected on Horopool:", ""]
        for watch in new_watches:
            lines.append(
                f"- {watch.title or 'Untitled'} | Listing: {watch.listing_no or 'N/A'} | "
                f"Price: {self._watch_price_text(watch)}"
            )
            lines.append(f"  {watch.url}")
        message.set_content("\n".join(lines))

        with smtplib.SMTP(cfg.smtp_host, cfg.smtp_port, timeout=20) as smtp:
            if cfg.use_starttls:
                smtp.starttls()
            if cfg.smtp_user and cfg.smtp_password:
                smtp.login(cfg.smtp_user, cfg.smtp_password)
            smtp.send_message(message)

    def _send_telegram(self, new_watches: list[Watch]) -> None:
        assert self.telegram_config
        cfg = self.telegram_config
        api_url = f"https://api.telegram.org/bot{cfg.bot_token}/sendMessage"

        messages = self._build_telegram_messages(new_watches)
        for text in messages:
            payload = {
                "chat_id": cfg.chat_id,
                "text": text,
                "disable_web_page_preview": cfg.disable_web_page_preview,
            }
            self._post_json(api_url, payload)

    def _build_telegram_messages(self, new_watches: list[Watch]) -> list[str]:
        header = f"Horopool alert: {len(new_watches)} new watch(es)"
        lines = [header, ""]
        for watch in new_watches:
            lines.append(
                f"- {watch.title or 'Untitled'} | Listing: {watch.listing_no or 'N/A'} | "
                f"Price: {self._watch_price_text(watch)}"
            )
            lines.append(watch.url)
            lines.append("")

        # Telegram sendMessage supports up to 4096 chars per message.
        max_len = 3800
        chunks: list[str] = []
        current: list[str] = []
        current_len = 0

        for line in lines:
            addition = len(line) + 1
            if current and current_len + addition > max_len:
                chunks.append("\n".join(current).strip())
                current = [line]
                current_len = addition
            else:
                current.append(line)
                current_len += addition

        if current:
            chunks.append("\n".join(current).strip())

        return chunks or [header]
