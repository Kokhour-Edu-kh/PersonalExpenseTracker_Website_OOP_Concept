"""Financial analytics and chart-aggregation service for Finora."""

import calendar
from datetime import date
from typing import Any

from database import DatabaseManager
from models import PAYMENT_METHOD_LABELS, format_money


class AnalyticsService:
    """Computes KPI metrics, trends, and category breakdowns from SQLite data."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def _previous_month(self, year: int, month: int) -> tuple[int, int]:
        if month == 1:
            return year - 1, 12
        return year, month - 1

    def _month_totals(self, year: int, month: int) -> tuple[int, int, int]:
        """Return (income_cents, expense_cents, tx_count) for the specified month."""
        prefix = f"{year:04d}-{month:02d}-%"
        row = self._db.fetch_one(
            """
            SELECT
                COALESCE(SUM(CASE WHEN type = 'income' THEN amount_cents ELSE 0 END), 0) AS income_cents,
                COALESCE(SUM(CASE WHEN type = 'expense' THEN amount_cents ELSE 0 END), 0) AS expense_cents,
                COUNT(*) AS tx_count
            FROM transactions
            WHERE transaction_date LIKE ?
            """,
            (prefix,),
        )
        return int(row["income_cents"]), int(row["expense_cents"]), int(row["tx_count"])

    @staticmethod
    def _pct_change(current: int, previous: int) -> float | None:
        if previous == 0:
            return None if current == 0 else 100.0
        return round(((current - previous) / previous) * 100, 1)

    def get_dashboard_summary(
        self,
        year: int,
        month: int,
        *,
        symbol: str = "$",
    ) -> dict[str, Any]:
        """Return headline KPIs for the selected month plus all-time net balance."""
        income_cents, expense_cents, tx_count = self._month_totals(year, month)
        net_cents = income_cents - expense_cents
        savings_rate = round((net_cents / income_cents) * 100, 1) if income_cents > 0 else 0.0

        prev_y, prev_m = self._previous_month(year, month)
        prev_income, prev_expense, _ = self._month_totals(prev_y, prev_m)

        all_time = self._db.fetch_one(
            """
            SELECT
                COALESCE(SUM(CASE WHEN type = 'income' THEN amount_cents ELSE -amount_cents END), 0) AS balance_cents,
                COUNT(*) AS total_tx
            FROM transactions
            """
        )
        total_balance_cents = int(all_time["balance_cents"])

        return {
            "year": year,
            "month": month,
            "period_label": f"{calendar.month_name[month]} {year}",
            "income_cents": income_cents,
            "formatted_income": format_money(income_cents, symbol=symbol),
            "income_change_pct": self._pct_change(income_cents, prev_income),
            "expense_cents": expense_cents,
            "formatted_expense": format_money(expense_cents, symbol=symbol),
            "expense_change_pct": self._pct_change(expense_cents, prev_expense),
            "net_cents": net_cents,
            "formatted_net": format_money(net_cents, symbol=symbol, show_sign=True),
            "savings_rate_pct": savings_rate,
            "total_balance_cents": total_balance_cents,
            "formatted_total_balance": format_money(total_balance_cents, symbol=symbol),
            "transaction_count": tx_count,
            "total_transaction_count": int(all_time["total_tx"]),
        }

    def get_category_breakdown(
        self,
        year: int,
        month: int,
        *,
        tx_type: str = "expense",
        symbol: str = "$",
    ) -> list[dict[str, Any]]:
        """Return spending or income grouped by category for a given month."""
        prefix = f"{year:04d}-{month:02d}-%"
        rows = self._db.fetch_all(
            """
            SELECT
                c.id,
                c.name,
                c.color,
                c.icon,
                SUM(t.amount_cents) AS total_cents,
                COUNT(t.id) AS tx_count
            FROM transactions t
            JOIN categories c ON c.id = t.category_id
            WHERE t.type = ? AND t.transaction_date LIKE ?
            GROUP BY c.id
            ORDER BY total_cents DESC
            """,
            (tx_type, prefix),
        )
        grand_total = sum(int(r["total_cents"]) for r in rows)
        items: list[dict[str, Any]] = []
        for row in rows:
            total = int(row["total_cents"])
            share = round((total / grand_total) * 100, 1) if grand_total > 0 else 0.0
            items.append(
                {
                    "category_id": int(row["id"]),
                    "name": row["name"],
                    "color": row["color"],
                    "icon": row["icon"],
                    "total_cents": total,
                    "total_amount": round(total / 100, 2),
                    "formatted_total": format_money(total, symbol=symbol),
                    "tx_count": int(row["tx_count"]),
                    "share_pct": share,
                }
            )
        return items

    def get_monthly_cashflow(
        self,
        *,
        months: int = 6,
        end_year: int | None = None,
        end_month: int | None = None,
        symbol: str = "$",
    ) -> list[dict[str, Any]]:
        """Return chronological monthly income, expense, and net totals for charts."""
        today = date.today()
        y = end_year or today.year
        m = end_month or today.month

        periods: list[tuple[int, int]] = []
        for _ in range(max(1, min(24, months))):
            periods.append((y, m))
            y, m = self._previous_month(y, m)
        periods.reverse()

        series: list[dict[str, Any]] = []
        for py, pm in periods:
            inc, exp, count = self._month_totals(py, pm)
            net = inc - exp
            series.append(
                {
                    "year": py,
                    "month": pm,
                    "label": f"{calendar.month_abbr[pm]} {str(py)[-2:]}",
                    "full_label": f"{calendar.month_name[pm]} {py}",
                    "income_cents": inc,
                    "expense_cents": exp,
                    "net_cents": net,
                    "income": round(inc / 100, 2),
                    "expense": round(exp / 100, 2),
                    "net": round(net / 100, 2),
                    "formatted_income": format_money(inc, symbol=symbol),
                    "formatted_expense": format_money(exp, symbol=symbol),
                    "formatted_net": format_money(net, symbol=symbol, show_sign=True),
                    "tx_count": count,
                }
            )
        return series

    def get_daily_spending(
        self,
        year: int,
        month: int,
        *,
        symbol: str = "$",
    ) -> list[dict[str, Any]]:
        """Return day-by-day expense totals for the selected month."""
        prefix = f"{year:04d}-{month:02d}-%"
        rows = self._db.fetch_all(
            """
            SELECT transaction_date, SUM(amount_cents) AS total_cents
            FROM transactions
            WHERE type = 'expense' AND transaction_date LIKE ?
            GROUP BY transaction_date
            ORDER BY transaction_date ASC
            """,
            (prefix,),
        )
        by_day = {int(r["transaction_date"][-2:]): int(r["total_cents"]) for r in rows}
        days_in_month = calendar.monthrange(year, month)[1]
        series: list[dict[str, Any]] = []
        for day in range(1, days_in_month + 1):
            cents = by_day.get(day, 0)
            series.append(
                {
                    "day": day,
                    "label": f"{day:02d}",
                    "amount_cents": cents,
                    "amount": round(cents / 100, 2),
                    "formatted": format_money(cents, symbol=symbol),
                }
            )
        return series

    def get_payment_method_breakdown(
        self,
        year: int,
        month: int,
        *,
        symbol: str = "$",
    ) -> list[dict[str, Any]]:
        """Return expense totals grouped by payment method for the selected month."""
        prefix = f"{year:04d}-{month:02d}-%"
        rows = self._db.fetch_all(
            """
            SELECT payment_method, SUM(amount_cents) AS total_cents, COUNT(*) AS tx_count
            FROM transactions
            WHERE type = 'expense' AND transaction_date LIKE ?
            GROUP BY payment_method
            ORDER BY total_cents DESC
            """,
            (prefix,),
        )
        total_all = sum(int(r["total_cents"]) for r in rows)
        return [
            {
                "method": row["payment_method"],
                "label": PAYMENT_METHOD_LABELS.get(row["payment_method"], row["payment_method"].title()),
                "total_cents": int(row["total_cents"]),
                "total_amount": round(int(row["total_cents"]) / 100, 2),
                "formatted_total": format_money(int(row["total_cents"]), symbol=symbol),
                "tx_count": int(row["tx_count"]),
                "share_pct": round((int(row["total_cents"]) / total_all) * 100, 1) if total_all > 0 else 0.0,
            }
            for row in rows
        ]
