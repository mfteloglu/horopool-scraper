# Horopool Watch Scraper

This is a scraper for second-hand Turkish watch market [horopool.com](https://www.horopool.com)

## Features

- Watch-only scraping (`/saat/...`)
- Full detail extraction (title, listing number, model, price, description, features, seller stats, images)
- CLI filters aligned with Horopool dashboard fields
- New listing detection with persistent SQLite state
- Notifications via Email, Telegram, and generic Webhook
- Live progress bar and final scrape counts
## Installation

Python 3.11+ is required.

### Option A: Install from local source

```bash
git clone https://github.com/mfteloglu/horopool-scraper.git
cd horopool-scraper
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

### Option B: Run without install

```bash
PYTHONPATH=src python3 -m horopool_scraper.cli --help
```

After installation, use:

```bash
horopool --help
```

## Quick Start

### 1. Scrape all watches

```bash
horopool scrape --pretty --output watches.json
```

### 2. Get live filter options from Horopool

```bash
horopool filters --pretty > filters.json
```

### 3. Track new watches (stateful)

```bash
horopool track --state-db .horopool_tracker.db --pretty
```

### 4. Continuous tracking every 10 minutes

```bash
horopool track --watch --interval 600 --state-db .horopool_tracker.db
```

## Filtering

Recommended workflow:
1. Run `horopool filters --pretty`.
2. Use exact returned values in filter flags.

Example:

```bash
horopool scrape \
  --brand "Rolex" \
  --brand "Omega" \
  --case-material "Çelik" \
  --bracelet-or-strap "Çelik" \
  --condition "İkinci El" \
  --production-year-min 2010 \
  --production-year-max 2024 \
  --min-price-usd 3000 \
  --max-price-usd 12000 \
  --has-box yes \
  --has-certificate yes \
  --query "Submariner" \
  --sort newest \
  --pretty --output filtered_watches.json
```

Notes:
- Repeatable flags should be provided multiple times (`--brand A --brand B`).
- `--has-box` and `--has-certificate` accept `any`, `yes`, `no`.

## Notifications

Notifications are sent in `track` mode when new watches are detected.

### Email

```bash
horopool track \
  --state-db .horopool_tracker.db \
  --email-to alerts@example.com \
  --email-from bot@example.com \
  --smtp-host smtp.example.com \
  --smtp-port 587 \
  --smtp-user smtp_user \
  --smtp-password smtp_password
```

### Telegram

```bash
horopool track \
  --state-db .horopool_tracker.db \
  --telegram-bot-token "123456:ABCDEF..." \
  --telegram-chat-id "-1001234567890"
```

### Webhook

```bash
horopool track \
  --state-db .horopool_tracker.db \
  --webhook-url https://example.com/webhook
```

### Multi-channel example

```bash
horopool track \
  --state-db .horopool_tracker.db \
  --telegram-bot-token "123456:ABCDEF..." \
  --telegram-chat-id "-1001234567890" \
  --email-to alerts@example.com \
  --email-from bot@example.com \
  --smtp-host smtp.example.com \
  --smtp-user smtp_user \
  --smtp-password smtp_password
```

## Environment Variables (optional)

Instead of passing secrets via CLI, you can use env vars:

- `HOROPOOL_WEBHOOK_URL`
- `HOROPOOL_EMAIL_TO`
- `HOROPOOL_EMAIL_FROM`
- `HOROPOOL_SMTP_HOST`
- `HOROPOOL_SMTP_USER`
- `HOROPOOL_SMTP_PASSWORD`
- `HOROPOOL_NO_STARTTLS` (`1|true|yes|on`)
- `HOROPOOL_TELEGRAM_BOT_TOKEN`
- `HOROPOOL_TELEGRAM_CHAT_ID`
- `HOROPOOL_TELEGRAM_ENABLE_PREVIEW` (`1|true|yes|on`)

A template file is included at `.env.example`.

Example:

```bash
export HOROPOOL_TELEGRAM_BOT_TOKEN="123456:ABCDEF..."
export HOROPOOL_TELEGRAM_CHAT_ID="-1001234567890"
horopool track --state-db .horopool_tracker.db
```

## TLS / SSL Errors

If you get `CERTIFICATE_VERIFY_FAILED`, use a CA bundle:

```bash
horopool scrape --ca-bundle /path/to/cacert.pem --pretty --output watches.json
```

Temporary workaround (less secure):

```bash
horopool scrape --insecure --pretty --output watches.json
```

## Output Fields

Each watch JSON item includes:
- `url`, `listing_no`, `title`, `brand`, `model`, `reference_no`
- `price_text`, `price_usd`
- `description`, `category`, `features`
- `image_urls`
- `seller_code`, `seller_join_year`, `seller_stats`
- `scraped_at`

## Development

Run tests:

```bash
python3 -m unittest discover -s tests -v
```

## License
MIT. See [LICENSE](LICENSE).
