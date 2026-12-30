-- Finora SQLite Database Schema
-- All monetary amounts are stored as INTEGER minor units (e.g., $12.50 -> 1250 cents)
-- to guarantee exact arithmetic without floating-point rounding errors.

-- 1. Categories: classifies every income and expense transaction
CREATE TABLE IF NOT EXISTS categories (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT    NOT NULL,
    type       TEXT    NOT NULL CHECK (type IN ('income', 'expense')),
    color      TEXT    NOT NULL DEFAULT '#10B981',
    icon       TEXT    NOT NULL DEFAULT 'tag',
    is_default INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
    created_at TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE (name, type)
);

-- 2. Transactions: individual income or expense entries
CREATE TABLE IF NOT EXISTS transactions (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id      INTEGER NOT NULL,
    type             TEXT    NOT NULL CHECK (type IN ('income', 'expense')),
    amount_cents     INTEGER NOT NULL CHECK (amount_cents > 0),
    description      TEXT    NOT NULL,
    notes            TEXT    NOT NULL DEFAULT '',
    transaction_date TEXT    NOT NULL
                             CHECK (
                                 length(transaction_date) = 10
                                 AND transaction_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
                             ),
    payment_method   TEXT    NOT NULL DEFAULT 'card'
                             CHECK (payment_method IN ('cash', 'card', 'bank_transfer', 'digital_wallet', 'other')),
    created_at       TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at       TEXT    NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT
);

-- 3. Budgets: monthly spending limit per category
CREATE TABLE IF NOT EXISTS budgets (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER NOT NULL,
    year        INTEGER NOT NULL CHECK (year >= 2000 AND year <= 2100),
    month       INTEGER NOT NULL CHECK (month >= 1 AND month <= 12),
    limit_cents INTEGER NOT NULL CHECK (limit_cents > 0),
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE (category_id, year, month),
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE
);

-- 4. Settings: application preferences stored as key-value pairs
CREATE TABLE IF NOT EXISTS settings (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Indexes to speed up dashboard summaries, filtering, and analytics queries
CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(transaction_date);
CREATE INDEX IF NOT EXISTS idx_transactions_category ON transactions(category_id);
CREATE INDEX IF NOT EXISTS idx_transactions_type_date ON transactions(type, transaction_date);
CREATE INDEX IF NOT EXISTS idx_budgets_year_month ON budgets(year, month);
