# Finora

**Take control of your money.**

Finora is a full-stack Personal Finance Web Application built with **Python (OOP)**, **Flask**, **SQLite**, **HTML5**, **CSS3**, **JavaScript**, **Jinja2**, and **Chart.js**.

It lets you track income and expenses, manage monthly budgets, visualize cash flow and spending trends, organize categories, export your ledger to CSV, and customize preferences — with all data persisted locally in a real SQLite database.

---

## Features

- **Financial Dashboard (`/`)** — Total net balance, monthly income, monthly expenses, monthly savings & savings rate, month-over-month comparison pills, 6-month Cash Flow combo chart, Expense Breakdown donut chart, recent transactions list, and live budget progress snapshot.
- **Transactions Management (`/transactions`)** — Full Create, Read, Update, and Delete (CRUD) workflow with live search, filters (type, category, payment method, date range), sorting, filtered summary totals, and **RFC-4180 CSV export**.
- **Monthly Budgets (`/budgets`)** — Set spending limits per expense category per month with automatic real-time progress bars, remaining allowance, and status badges (`On Track`, `Near Limit`, `Exceeded`).
- **Financial Analytics (`/analytics`)** — Interactive Chart.js visualizations including 3M / 6M / 12M Cash Flow trends, daily spending bar chart, payment methods breakdown, and top expense / income category distributions.
- **Category Management (`/categories`)** — Pre-seeded starter categories (10 expense + 5 income) plus custom category creation, editing with curated color swatches, transaction counts/totals, and safe delete protection (`ON DELETE RESTRICT` blocks removing categories that still have transactions).
- **Application Settings (`/settings`)** — Persist display currency (10 currencies with symbols), date format, **Light / Dark theme**, and budget alert threshold directly in SQLite. Includes one-click **Load Sample Data** (4 months of realistic entries when your ledger is empty), full CSV backup download, and a confirmed **Clear Ledger** action.
- **Responsive UI** — Modern fintech design with tabular numerals, mobile slide-in sidebar drawer, toast notifications, and custom confirmation modals.

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| Backend | Python 3.14, OOP architecture, Flask 3.1 |
| Database | SQLite (`sqlite3` with parameterized queries, WAL mode, FK constraints) |
| Templates | Jinja2 |
| Frontend | HTML5, CSS3 (custom design tokens + dark mode), Vanilla JavaScript |
| Charts | Chart.js 4 |
| Testing | pytest |

---

## Key Engineering Highlights

- **Exact Money Storage (Integer Minor Units):** All amounts are stored as integers in cents (e.g., `$18.50` → `1850`) and parsed with Python's `Decimal` (`ROUND_HALF_UP`) to avoid floating-point rounding bugs.
- **SQL Injection Protection:** Every SQL query uses parameterized `?` placeholders via `DatabaseManager`.
- **Relational Integrity:** Enforces `PRAGMA foreign_keys = ON`, `CHECK` constraints (positive amounts, valid types, valid `YYYY-MM-DD` dates, months 1–12), `UNIQUE` constraints, `ON DELETE RESTRICT` on transactions, and `ON DELETE CASCADE` on budgets.
- **Clean Separation of Concerns:** Thin Flask routes delegate to dedicated service classes, which validate data using OOP domain models and persist through `DatabaseManager`.

---

## Project Structure

```text
Website/
├── app.py                   # Flask Application Factory & entry point
├── config.py                # OOP configuration classes (Config, DevelopmentConfig, TestingConfig)
├── requirements.txt         # Python dependencies
├── .env.example             # Optional environment variable template
├── .gitignore               # Excludes .venv, .env, DB files, caches
├── instance/
│   └── finora.db            # Local SQLite database (auto-created on first run, gitignored)
├── database/
│   ├── schema.sql           # Tables (categories, transactions, budgets, settings) & indexes
│   └── db_manager.py        # DatabaseManager class (connections, transactions, seeding, queries)
├── models/
│   ├── money.py             # Decimal-safe to_cents(), cents_to_decimal(), format_money()
│   ├── category.py          # Category OOP model
│   ├── transaction.py       # Transaction OOP model
│   ├── budget.py            # Budget OOP model with utilization & status methods
│   └── setting.py           # Setting OOP model
├── services/
│   ├── exceptions.py        # ValidationError, NotFoundError, ConflictError
│   ├── expense_service.py   # Transactions CRUD, categories CRUD, filtering, CSV export, sample data
│   ├── budget_service.py    # Monthly budgets & real-time spent calculations
│   ├── analytics_service.py # KPI summaries, cash flow, daily & category breakdowns
│   └── settings_service.py  # App preferences, currencies, theme, alert thresholds
├── routes/
│   ├── helpers.py           # Shared service getters, period parser, JSON error mapping
│   ├── pages.py             # HTML page routes (Jinja2 views)
│   └── api.py               # RESTful JSON API routes (/api/*)
├── templates/               # Jinja2 templates (base, dashboard, transactions, budgets, analytics, categories, settings, error)
├── static/
│   ├── css/                 # Design system (tokens.css, layout.css, components.css)
│   └── js/                  # Interactive UI & Chart.js modules
└── tests/                   # Automated pytest test suite (31 tests across Stages 1–5)
```

---

## How to Run

### Prerequisites

- **Python 3.10+** (tested with Python 3.14.3)
- Modern web browser (Chrome, Edge, Firefox, Safari)
- Internet connection (for Google Fonts and Chart.js CDN)

### 1. Open a terminal in the project folder

```powershell
cd "c:\Users\MSI PC\OneDrive\Desktop\Antigravity\Room_management\Website"
```

### 2. Create & activate the virtual environment (Windows PowerShell)

If `.venv` does not already exist, create it first:

```powershell
python -m venv .venv
```

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

> **macOS / Linux:**
> ```bash
> python3 -m venv .venv
> source .venv/bin/activate
> ```

### 3. Install dependencies

```powershell
pip install -r requirements.txt
```

### 4. (Optional) Configure environment variables

Copy `.env.example` to `.env` if you want to customize `FINORA_SECRET_KEY` or `FLASK_DEBUG`:

```powershell
Copy-Item .env.example .env
```

### 5. Start Finora

```powershell
python app.py
```

Open your browser and go to:

**http://127.0.0.1:5000**

On first startup, Finora automatically creates `instance/finora.db`, initializes all tables and indexes, and seeds default categories and settings.

### 6. Explore with sample data (optional)

When your ledger is empty, click **Load Sample Data** on the Dashboard welcome banner (or in **Settings → Data & Export**) to insert 4 months of realistic transactions and current-month budgets.

---

## Running Automated Tests

With `.venv` activated:

```powershell
pytest -v
```

Or directly without activating `.venv`:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

Current suite: **31 tests** covering:
- Project layout & configuration inheritance (`tests/test_stage1_setup.py`)
- SQLite schema, constraints, SQL injection safety, and disk persistence (`tests/test_stage2_database.py`)
- OOP domain models & Decimal money helpers (`tests/test_stage3_models.py`)
- Business logic services & sample data workflow (`tests/test_stage4_services.py`)
- HTML pages, REST API CRUD, CSV export, budgets, analytics, and settings (`tests/test_stage5_routes.py`)

---

## API Overview

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/dashboard?year=YYYY&month=MM` | KPIs, recent transactions, expense donut, 6M cash flow, budget summary |
| `GET` | `/api/analytics?year=YYYY&month=MM&months=6` | Full analytics dataset (3M/6M/12M trend, daily spend, payment methods) |
| `GET` | `/api/transactions` | List transactions with optional `search`, `type`, `category_id`, `payment_method`, `start_date`, `end_date`, `sort`, `limit` |
| `POST` | `/api/transactions` | Create a transaction |
| `GET` | `/api/transactions/<id>` | Fetch one transaction |
| `PUT` | `/api/transactions/<id>` | Update a transaction |
| `DELETE` | `/api/transactions/<id>` | Delete a transaction |
| `GET` | `/api/transactions/export` | Download filtered transactions as CSV |
| `GET` | `/api/categories` | List categories (`?type=income\|expense`, `?with_counts=1`) |
| `POST` | `/api/categories` | Create a category |
| `PUT` | `/api/categories/<id>` | Update a category |
| `DELETE` | `/api/categories/<id>` | Delete an unused category |
| `GET` | `/api/budgets?year=YYYY&month=MM` | List monthly budgets with live spent totals |
| `POST` | `/api/budgets` | Create or update a category's monthly budget |
| `DELETE` | `/api/budgets/<id>` | Delete a budget |
| `GET` | `/api/settings` | Read all saved preferences |
| `PUT` | `/api/settings` | Update currency, date format, theme, or alert threshold |
| `POST` | `/api/settings/sample-data` | Populate sample dataset (only when ledger is empty) |
| `DELETE` | `/api/settings/transactions` | Delete all transactions (keeps categories & settings) |

---

## Architecture Flow

```text
Browser (HTML / CSS / JS / Chart.js)
   │  Page navigation or fetch('/api/...')
   ▼
routes/ (pages.py, api.py)
   │  Validates HTTP input & maps service errors to 400 / 404 / 409
   ▼
services/ (ExpenseService, BudgetService, AnalyticsService, SettingsService)
   │  Applies business rules using OOP models/
   ▼
database/db_manager.py
   │  Executes parameterized SQLite queries
   ▼
instance/finora.db
```

---

## Development Roadmap

- [x] Stage 1: Project architecture and environment
- [x] Stage 2: Database design and implementation
- [x] Stage 3: Python OOP models
- [x] Stage 4: Business logic and services
- [x] Stage 5: Flask routes and backend integration
- [x] Stage 6: UI/UX design system and frontend development
- [x] Stage 7: Connect frontend with backend
- [x] Stage 8: Testing, debugging and final polishing
