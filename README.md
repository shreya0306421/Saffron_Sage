# Saffron & Sage

A responsive restaurant ordering and management system built with Flask, MySQL, HTML, CSS and JavaScript. Customers can explore the menu, search and filter dishes, manage a cart, place delivery orders, view order history and review delivered meals. Restaurant administrators can manage dishes and categories, track orders and customers, and review sales analytics.

## Project structure

```text
.
├── app.py
├── config.py
├── requirements.txt
├── .env.example
├── database/
│   └── schema.sql
├── backend/
│   ├── food.py             # Flask pages and JSON APIs
│   └── models.py           # MySQL connection helpers
└── frontend/
    ├── templates/          # Jinja HTML pages
    └── static/
        ├── css/styles.css
        └── js/              # Storefront, authentication and admin logic
```

## Requirements

- Python 3.10 or newer
- MySQL 8.0 or newer
- A web browser with internet access for Google Fonts and the hosted food photography

## Install and run

1. Create and activate a virtual environment:

   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

   On macOS or Linux, activate with `source .venv/bin/activate`.

2. Install Python packages:

   ```shell
   python -m pip install -r requirements.txt
   ```

3. Create the database and sample menu. Run this from the project root:

   ```shell
   mysql -u root -p < database/schema.sql
   ```

   If your MySQL installation uses a different account, substitute it for `root`.

4. Copy `.env.example` to `.env` and set the MySQL password and a private Flask secret key. PowerShell example:

   ```powershell
   Copy-Item .env.example .env
   ```

   Set `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` and `SECRET_KEY` in `.env` as needed. `DB_NAME` should match the database created by `database/schema.sql` (`saffron_sage` by default).

5. Start the app:

   ```shell
   python app.py
   ```

6. Open [http://127.0.0.1:5000](http://127.0.0.1:5000).

The first account created becomes the restaurant administrator. Create it from **Create an account**. This first account is routed to `/admin`; subsequent registrations are customer accounts. If you already have an admin and need to promote another account, run:

```sql
USE saffron_sage;
UPDATE users SET role='admin' WHERE email='owner@example.com';
```

## Main pages

- `/` — customer menu and cart
- `/login` and `/register` — account access
- `/admin` — admin workspace (administrator account required)

## Included flows

- MySQL-backed registration and login using hashed passwords and Flask sessions
- Menu categories, search, dish ratings, favourites and local cart persistence
- Validated checkout with delivery details, order items and payment records
- Customer order history and reviews for delivered dishes
- Admin dish create, edit, price changes and archive operations
- Admin category creation and archive, order status updates, customer list, sales charts and popular dishes
- Responsive layout for desktop, tablet and mobile

## Notes

- The sample dish images and web fonts are hosted remotely; internet access is needed to load them.
- The included checkout records cash-on-delivery or card-on-delivery intent. A payment gateway is not connected.
- Use a unique random `SECRET_KEY` before deployment. Set `FLASK_DEBUG=0` outside local development and run Flask behind a production WSGI server for deployment.
