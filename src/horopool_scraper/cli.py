from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Callable

from .models import WatchFilter
from .notify import EmailConfig, Notifier, TelegramConfig
from .scraper import HoropoolScraper
from .storage import WatchStore
from .tracker import WatchTracker


def _get_arg_or_env(value: str | None, env_var: str) -> str | None:
    if value:
        return value
    env_value = os.getenv(env_var)
    return env_value or None


def _get_bool_flag_or_env(arg_value: bool, env_var: str) -> bool:
    if arg_value:
        return True
    env_value = os.getenv(env_var)
    if not env_value:
        return False
    return env_value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_bool_choice(value: str | None) -> bool | None:
    if value is None or value == "any":
        return None
    if value == "yes":
        return True
    if value == "no":
        return False
    raise ValueError(f"Unsupported bool-like value: {value}")


def _build_watch_filter(args: argparse.Namespace) -> WatchFilter:
    return WatchFilter(
        category=args.category,
        brand=args.brand,
        case_material=args.case_material,
        bracelet_or_strap=args.bracelet_or_strap,
        production_year_min=args.production_year_min,
        production_year_max=args.production_year_max,
        condition=args.condition,
        has_box=_parse_bool_choice(args.has_box),
        has_certificate=_parse_bool_choice(args.has_certificate),
        min_price_usd=args.min_price_usd,
        max_price_usd=args.max_price_usd,
        query=args.query,
        sort=args.sort,
    )


def _add_common_scraper_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--base-url", default="https://www.horopool.com", help="Horopool base URL")
    parser.add_argument("--max-pages", type=int, default=20, help="Maximum listing pages to scan")
    parser.add_argument("--workers", type=int, default=8, help="Concurrent detail page workers")
    parser.add_argument("--timeout", type=float, default=25.0, help="HTTP timeout in seconds")
    parser.add_argument("--retries", type=int, default=3, help="HTTP retry count")
    parser.add_argument("--ca-bundle", help="Path to CA bundle PEM file for TLS verification")
    parser.add_argument(
        "--insecure",
        action="store_true",
        help="Disable TLS certificate verification (not recommended)",
    )


def _add_filter_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--category", action="append", help="Category filter (repeatable)")
    parser.add_argument("--brand", action="append", help="Brand filter (repeatable)")
    parser.add_argument("--case-material", action="append", help="Case material filter (repeatable)")
    parser.add_argument("--bracelet-or-strap", action="append", help="Bracelet/strap filter (repeatable)")
    parser.add_argument("--condition", action="append", help="Condition filter (repeatable)")
    parser.add_argument("--production-year-min", type=int, help="Minimum production year")
    parser.add_argument("--production-year-max", type=int, help="Maximum production year")
    parser.add_argument("--min-price-usd", type=float, help="Minimum USD price")
    parser.add_argument("--max-price-usd", type=float, help="Maximum USD price")
    parser.add_argument("--has-box", choices=["any", "yes", "no"], default="any", help="Filter by original box")
    parser.add_argument(
        "--has-certificate",
        choices=["any", "yes", "no"],
        default="any",
        help="Filter by certificate",
    )
    parser.add_argument("--query", help="Text query against title/brand/model/reference/description")
    parser.add_argument(
        "--sort",
        choices=["newest", "price_asc", "price_desc"],
        default="newest",
        help="Output sort order",
    )


def _build_scraper(args: argparse.Namespace) -> HoropoolScraper:
    return HoropoolScraper(
        base_url=args.base_url,
        max_pages=args.max_pages,
        workers=args.workers,
        timeout=args.timeout,
        retries=args.retries,
        verify_tls=not args.insecure,
        ca_bundle=args.ca_bundle,
    )


def _watches_to_json_payload(watches: list) -> list[dict[str, object]]:
    return [watch.to_dict() for watch in watches]


def _write_json(path: str | None, payload: dict[str, object], pretty: bool = False) -> None:
    encoded = json.dumps(payload, ensure_ascii=False, indent=2 if pretty else None)
    if path:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(encoded)
            if pretty:
                fh.write("\n")
        return
    print(encoded)


def _create_progress_reporter(label: str) -> Callable[[int, int], None]:
    width = 32
    last_key: tuple[int, int] | None = None

    def report(done: int, total: int) -> None:
        nonlocal last_key
        key = (done, total)
        if key == last_key:
            return
        last_key = key

        if total <= 0:
            print(f"{label}: no watches found.", file=sys.stderr)
            return

        ratio = min(1.0, max(0.0, done / total))
        filled = int(width * ratio)
        bar = "#" * filled + "-" * (width - filled)
        percent = int(ratio * 100)
        print(f"\r{label} [{bar}] {done}/{total} ({percent}%)", end="", file=sys.stderr, flush=True)
        if done >= total:
            print(file=sys.stderr, flush=True)

    return report


def _make_notifier(args: argparse.Namespace) -> Notifier | None:
    webhook_url = _get_arg_or_env(args.webhook_url, "HOROPOOL_WEBHOOK_URL")

    email_to = _get_arg_or_env(args.email_to, "HOROPOOL_EMAIL_TO")
    email_from = _get_arg_or_env(args.email_from, "HOROPOOL_EMAIL_FROM")
    smtp_host = _get_arg_or_env(args.smtp_host, "HOROPOOL_SMTP_HOST")
    smtp_user = _get_arg_or_env(args.smtp_user, "HOROPOOL_SMTP_USER")
    smtp_password = _get_arg_or_env(args.smtp_password, "HOROPOOL_SMTP_PASSWORD")
    no_starttls = _get_bool_flag_or_env(args.no_starttls, "HOROPOOL_NO_STARTTLS")

    email_config = None
    if email_to:
        missing = [x for x in [smtp_host, email_from] if not x]
        if missing:
            raise ValueError("When --email-to is set, --smtp-host and --email-from are required.")
        email_config = EmailConfig(
            smtp_host=smtp_host,
            smtp_port=args.smtp_port,
            smtp_user=smtp_user,
            smtp_password=smtp_password,
            from_email=email_from,
            to_email=email_to,
            use_starttls=not no_starttls,
        )

    telegram_bot_token = _get_arg_or_env(args.telegram_bot_token, "HOROPOOL_TELEGRAM_BOT_TOKEN")
    telegram_chat_id = _get_arg_or_env(args.telegram_chat_id, "HOROPOOL_TELEGRAM_CHAT_ID")
    telegram_enable_preview = _get_bool_flag_or_env(
        args.telegram_enable_preview,
        "HOROPOOL_TELEGRAM_ENABLE_PREVIEW",
    )

    telegram_config = None
    if telegram_bot_token or telegram_chat_id:
        missing = [x for x in [telegram_bot_token, telegram_chat_id] if not x]
        if missing:
            raise ValueError(
                "Telegram notifications require both --telegram-bot-token and --telegram-chat-id."
            )
        telegram_config = TelegramConfig(
            bot_token=telegram_bot_token,
            chat_id=telegram_chat_id,
            disable_web_page_preview=not telegram_enable_preview,
        )

    if not webhook_url and not email_config and not telegram_config:
        return None

    return Notifier(
        webhook_url=webhook_url,
        email_config=email_config,
        telegram_config=telegram_config,
    )


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="horopool",
        description="Scrape Horopool watches with filtering and new-listing tracking.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    scrape_parser = subparsers.add_parser("scrape", help="Fetch watches with full details")
    _add_common_scraper_args(scrape_parser)
    _add_filter_args(scrape_parser)
    scrape_parser.add_argument("--output", help="Output JSON file path")
    scrape_parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON")
    scrape_parser.add_argument(
        "--include-dashboard-filters",
        action="store_true",
        help="Include discovered dashboard filter options in output payload",
    )

    filters_parser = subparsers.add_parser("filters", help="Fetch available dashboard filters")
    _add_common_scraper_args(filters_parser)
    filters_parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON")

    track_parser = subparsers.add_parser("track", help="Track and notify newly added watches")
    _add_common_scraper_args(track_parser)
    _add_filter_args(track_parser)
    track_parser.add_argument("--state-db", default=".horopool_tracker.db", help="SQLite state database path")
    track_parser.add_argument("--watch", action="store_true", help="Run continuously")
    track_parser.add_argument("--interval", type=int, default=900, help="Polling interval seconds")
    track_parser.add_argument("--webhook-url", help="Webhook URL for new watch notifications")
    track_parser.add_argument("--email-to", help="Email recipient for new watch notifications")
    track_parser.add_argument("--email-from", help="Email sender address")
    track_parser.add_argument("--smtp-host", help="SMTP host")
    track_parser.add_argument("--smtp-port", type=int, default=587, help="SMTP port")
    track_parser.add_argument("--smtp-user", help="SMTP username")
    track_parser.add_argument("--smtp-password", help="SMTP password")
    track_parser.add_argument("--no-starttls", action="store_true", help="Disable SMTP STARTTLS")
    track_parser.add_argument("--telegram-bot-token", help="Telegram bot token")
    track_parser.add_argument("--telegram-chat-id", help="Telegram chat id (e.g. 12345 or -100...)")
    track_parser.add_argument(
        "--telegram-enable-preview",
        action="store_true",
        help="Enable Telegram URL previews (disabled by default)",
    )
    track_parser.add_argument("--output", help="Optional JSON output path for run result")
    track_parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON")

    return parser


def _run_filters_command(args: argparse.Namespace) -> int:
    scraper = _build_scraper(args)
    payload = {"dashboard_filters": scraper.fetch_dashboard_filters()}
    _write_json(None, payload, pretty=args.pretty)
    return 0


def _run_scrape_command(args: argparse.Namespace) -> int:
    scraper = _build_scraper(args)
    watch_filter = _build_watch_filter(args)
    progress_reporter = _create_progress_reporter("Scraping watch details")
    result = scraper.scrape_watches(filters=watch_filter, progress_callback=progress_reporter)

    payload: dict[str, object] = {
        "count": len(result.watches),
        "scraped_count": result.scraped_count,
        "failed_count": len(result.failed_urls),
        "failed_urls": result.failed_urls,
        "watches": _watches_to_json_payload(result.watches),
    }
    if args.include_dashboard_filters:
        payload["dashboard_filters"] = result.dashboard_filters

    _write_json(args.output, payload, pretty=args.pretty)
    print(
        f"Scraped watches: {result.scraped_count} | Returned after filters: {len(result.watches)}",
        file=sys.stderr,
    )
    return 0


def _run_track_command(args: argparse.Namespace) -> int:
    scraper = _build_scraper(args)
    watch_filter = _build_watch_filter(args)
    store = WatchStore(args.state_db)
    notifier = _make_notifier(args)
    tracker = WatchTracker(scraper=scraper, store=store, notifier=notifier)
    progress_reporter = _create_progress_reporter("Scraping watch details")

    if args.watch:
        tracker.run_forever(
            interval_seconds=args.interval,
            filters=watch_filter,
            progress_callback=progress_reporter,
        )
        return 0

    result = tracker.run_once(filters=watch_filter, progress_callback=progress_reporter)
    payload = {
        "seen_at": result.seen_at,
        "seen_total": result.seen_total,
        "new_count": len(result.new_watches),
        "new_watches": _watches_to_json_payload(result.new_watches),
    }
    _write_json(args.output, payload, pretty=args.pretty)
    print(f"Scraped watches: {result.seen_total}", file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    handlers = {
        "filters": _run_filters_command,
        "scrape": _run_scrape_command,
        "track": _run_track_command,
    }

    try:
        handler = handlers.get(args.command)
        if handler is None:
            parser.print_help()
            return 1
        return handler(args)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
