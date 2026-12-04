ZRTCOIN — starter Telegram Mini App

1. Deploy this folder to a Python host supporting persistent storage.
2. Set environment variable BOT_TOKEN to the token from BotFather (keep it secret).
3. Start command: gunicorn app:app
4. Set Telegram bot's Mini App URL to the deployed HTTPS URL using BotFather.
5. Open the Mini App through Telegram. The backend verifies Telegram initData.

Important:
- This is a starter prototype, not production-ready financial software.
- Do not promise or enable real-money withdrawals without legal, payment, fraud and security review.
- SQLite requires persistent disk on the host. For multi-instance production use PostgreSQL.
- Energy regen is configured in app.py; adjust REGEN_PER_SEC after deciding exact balance.
- Tasks and referral rewards are not implemented yet.
