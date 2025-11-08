# Email Verification Test System

A production-quality end-to-end test system for user registration and email verification testing.

## Features

- Generate realistic U.S. user identities
- Create temporary email inboxes using various providers
- Register users via API or UI
- Automatically verify email addresses by parsing verification links/OTPs
- Generate detailed CSV reports

## Supported Email Providers

1. **Mail.tm** (default, free)
2. Mailtrap (SMTP capture)
3. MailSlurp (paid, more robust)

## Prerequisites

- Python 3.10+
- Docker and Docker Compose (for containerized execution)
- API keys for your chosen email provider

## Installation

1. Clone the repository
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and configure your settings

## Usage

1. Generate test accounts:
   ```bash
   python generate_accounts.py --count 50 --out accounts.json
   ```

2. Run the verification process:
   ```bash
   python register_and_verify.py --accounts accounts.json --provider mailtm --concurrency 5
   ```

## Configuration

Copy `.env.example` to `.env` and update the following variables:

```env
# Target application
TARGET_REG_URL=https://staging.example.com/api/auth/signup
TARGET_VERIFY_PATTERN=r"https?://[^\\s']+/verify[^\\s'\"<>]+"

# Email provider (mailtm, mailtrap, or mailslurp)
INBOX_PROVIDER=mailtm

# Concurrency and rate limiting
CONCURRENCY=5
BATCH_SIZE=10
RETRY_COUNT=3
RATE_LIMIT_MS=1000

# Mail.tm configuration (if using mailtm provider)
MAILTM_API_URL=https://api.mail.tm

# Mailtrap configuration (if using mailtrap provider)
MAILTRAP_API_KEY=your_api_key
MAILTRAP_INBOX_ID=your_inbox_id

# MailSlurp configuration (if using mailslurp provider)
MAILSLURP_API_KEY=your_api_key
```

## License

MIT
