# OCR Voucher Bot

Flask voucher web app plus Telegram OCR bot for receipt processing.

## Project Layout

```text
.
├── main.py                 # Runtime entry point: Telegram bot + voucher Flask server
├── voucher.py              # Flask routes, voucher pages, PDF/email flows
├── database.py             # Database setup and query helpers
├── connectivity.py         # Internet/server health checks
├── templates/              # Flask HTML templates
├── static/                 # Flask static assets and browser JavaScript
├── requirements.txt        # Python dependencies
├── Dockerfile              # Container runtime
├── .env.example            # Required environment variable template
└── test_auth.py            # Manual auth/database smoke test
```

## Local Setup

```bash
python -m venv env
source env/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Fill `.env` with the Telegram bot token, database credentials, Flask secret, and SMTP credentials.

## Run

```bash
python main.py
```

The app starts the voucher Flask server on port `5000` and starts Telegram polling from the same process.

Local URLs:

- `http://127.0.0.1:5000`
- `http://<your-local-ip>:5000`

## Docker

Build:

```bash
docker build -t ocr-voucher-bot .
```

Run with environment variables:

```bash
docker run --env-file .env -p 5000:5000 ocr-voucher-bot
```

## Development Notes

- Do not commit `.env`, virtual environments, logs, Flask session files, or backup files.
- Keep `main.py` as the entry point unless the bot/server startup flow is intentionally refactored.
- `test_auth.py` talks to the configured database and should be treated as a smoke test, not an isolated unit test.
