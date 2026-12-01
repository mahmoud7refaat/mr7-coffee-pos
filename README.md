# MR7 Coffee POS (Flask)

A small point-of-sale web app for a cafe (MR7 Coffee), built with Flask and SQLite. The interface is in Arabic.

## What it does

- Login page (session based)
- Order screen with 10 tables, a menu with categories and "best seller" buttons
- Percent discount and service charge, and a payment method per invoice
- Invoice history with search, delete and a print-style receipt view
- Dashboard with sales reports
- Add and delete menu items from the UI

The database (`cafe_system.db`) is created on first run with a sample menu. All data in the repo is sample data.

## Run

```bash
pip install -r requirements.txt
export SECRET_KEY="change-me"        # optional, random if unset
export ADMIN_PASSWORD="your-password" # optional, random if unset (printed once)
python app.py
```

Open http://127.0.0.1:5000 and sign in as `admin`. Set `FLASK_DEBUG=1` only for local development.

## Known limitations

- Any logged-in user can delete invoices and menu items (no per-role checks).
- No CSRF protection on the POST routes.
- Printing is not implemented as hardware printing; the receipt view uses the browser's print dialog.
- Not intended for production use as is.

## License

MIT, see [LICENSE](LICENSE).
