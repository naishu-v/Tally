from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import uuid4

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt


DATE_FORMAT = "%Y-%m-%d"
VALID_TRANSACTION_TYPES = {"income", "expense"}
VALID_FREQUENCIES = {"weekly", "monthly"}


@dataclass
class Transaction:
    amount: float
    category: str
    transaction_type: str
    date: str
    description: str = ""
    id: str = field(default_factory=lambda: uuid4().hex)
    recurring_id: str = ""

    def __post_init__(self) -> None:
        self.category = self.category.strip().title()
        self.transaction_type = self.transaction_type.strip().lower()
        self.description = self.description.strip()
        self.recurring_id = self.recurring_id.strip()

        if self.transaction_type not in VALID_TRANSACTION_TYPES:
            raise ValueError("transaction_type must be 'income' or 'expense'.")

        datetime.strptime(self.date, DATE_FORMAT)

        if self.amount <= 0:
            raise ValueError("amount must be greater than 0.")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Transaction":
        payload = dict(data)
        payload.setdefault("id", uuid4().hex)
        payload.setdefault("recurring_id", "")
        return cls(**payload)


@dataclass
class Budget:
    category: str
    monthly_limit: float
    id: str = field(default_factory=lambda: uuid4().hex)

    def __post_init__(self) -> None:
        self.category = self.category.strip().title()
        if self.monthly_limit <= 0:
            raise ValueError("monthly_limit must be greater than 0.")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Budget":
        payload = dict(data)
        payload.setdefault("id", uuid4().hex)
        return cls(**payload)


@dataclass
class RecurringTransaction:
    amount: float
    category: str
    transaction_type: str
    start_date: str
    frequency: str
    description: str = ""
    id: str = field(default_factory=lambda: uuid4().hex)
    last_processed: str = ""

    def __post_init__(self) -> None:
        self.category = self.category.strip().title()
        self.transaction_type = self.transaction_type.strip().lower()
        self.frequency = self.frequency.strip().lower()
        self.description = self.description.strip()

        if self.transaction_type not in VALID_TRANSACTION_TYPES:
            raise ValueError("transaction_type must be 'income' or 'expense'.")

        if self.frequency not in VALID_FREQUENCIES:
            raise ValueError("frequency must be 'weekly' or 'monthly'.")

        datetime.strptime(self.start_date, DATE_FORMAT)
        if self.last_processed:
            datetime.strptime(self.last_processed, DATE_FORMAT)

        if self.amount <= 0:
            raise ValueError("amount must be greater than 0.")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RecurringTransaction":
        payload = dict(data)
        payload.setdefault("id", uuid4().hex)
        payload.setdefault("last_processed", "")
        return cls(**payload)


class ExpenseTracker:
    def __init__(
        self,
        data_file: str = "transactions.json",
        budget_file: str = "budgets.json",
        recurring_file: str = "recurring_transactions.json",
    ) -> None:
        self.data_file = Path(data_file)
        self.budget_file = Path(budget_file)
        self.recurring_file = Path(recurring_file)
        self.transactions: list[Transaction] = []
        self.budgets: list[Budget] = []
        self.recurring_transactions: list[RecurringTransaction] = []
        self.load_transactions()
        self.load_budgets()
        self.load_recurring_transactions()
        self.apply_recurring_transactions()

    def save_transactions(self) -> None:
        payload = [transaction.to_dict() for transaction in self.transactions]
        self.data_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def load_transactions(self) -> None:
        if not self.data_file.exists():
            self.transactions = []
            return
        data = json.loads(self.data_file.read_text(encoding="utf-8"))
        self.transactions = [Transaction.from_dict(item) for item in data]

    def save_budgets(self) -> None:
        payload = [budget.to_dict() for budget in self.budgets]
        self.budget_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def load_budgets(self) -> None:
        if not self.budget_file.exists():
            self.budgets = []
            return
        data = json.loads(self.budget_file.read_text(encoding="utf-8"))
        self.budgets = [Budget.from_dict(item) for item in data]

    def save_recurring_transactions(self) -> None:
        payload = [item.to_dict() for item in self.recurring_transactions]
        self.recurring_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def load_recurring_transactions(self) -> None:
        if not self.recurring_file.exists():
            self.recurring_transactions = []
            return
        data = json.loads(self.recurring_file.read_text(encoding="utf-8"))
        self.recurring_transactions = [RecurringTransaction.from_dict(item) for item in data]

    def add_transaction(self, transaction: Transaction) -> None:
        self.transactions.append(transaction)
        self.transactions.sort(key=lambda item: item.date)
        self.save_transactions()

    def update_transaction(self, transaction_id: str, updated_transaction: Transaction) -> bool:
        for index, transaction in enumerate(self.transactions):
            if transaction.id == transaction_id:
                updated_transaction.id = transaction_id
                updated_transaction.recurring_id = transaction.recurring_id
                self.transactions[index] = updated_transaction
                self.transactions.sort(key=lambda item: item.date)
                self.save_transactions()
                return True
        return False

    def delete_transaction(self, transaction_id: str) -> bool:
        original_count = len(self.transactions)
        self.transactions = [item for item in self.transactions if item.id != transaction_id]
        if len(self.transactions) != original_count:
            self.save_transactions()
            return True
        return False

    def get_transaction(self, transaction_id: str) -> Transaction | None:
        return next((item for item in self.transactions if item.id == transaction_id), None)

    def set_budget(self, budget: Budget) -> None:
        existing = next((item for item in self.budgets if item.category == budget.category), None)
        if existing:
            existing.monthly_limit = budget.monthly_limit
        else:
            self.budgets.append(budget)
        self.budgets.sort(key=lambda item: item.category)
        self.save_budgets()

    def get_budget(self, budget_id: str) -> Budget | None:
        return next((item for item in self.budgets if item.id == budget_id), None)

    def update_budget(self, budget_id: str, updated_budget: Budget) -> bool:
        for index, budget in enumerate(self.budgets):
            if budget.id == budget_id:
                updated_budget.id = budget_id
                self.budgets[index] = updated_budget
                self.budgets.sort(key=lambda item: item.category)
                self.save_budgets()
                return True
        return False

    def delete_budget(self, budget_id: str) -> bool:
        original_count = len(self.budgets)
        self.budgets = [item for item in self.budgets if item.id != budget_id]
        if len(self.budgets) != original_count:
            self.save_budgets()
            return True
        return False

    def add_recurring_transaction(self, recurring: RecurringTransaction) -> None:
        self.recurring_transactions.append(recurring)
        self.recurring_transactions.sort(key=lambda item: item.start_date)
        self.save_recurring_transactions()
        self.apply_recurring_transactions()

    def apply_recurring_transactions(self, today: date | None = None) -> int:
        today = today or date.today()
        created = 0
        for recurring in self.recurring_transactions:
            next_date = self._next_due_date(recurring)
            while next_date <= today:
                exists = any(
                    transaction.recurring_id == recurring.id and transaction.date == next_date.strftime(DATE_FORMAT)
                    for transaction in self.transactions
                )
                if not exists:
                    self.transactions.append(
                        Transaction(
                            amount=recurring.amount,
                            category=recurring.category,
                            transaction_type=recurring.transaction_type,
                            date=next_date.strftime(DATE_FORMAT),
                            description=recurring.description,
                            recurring_id=recurring.id,
                        )
                    )
                    created += 1
                recurring.last_processed = next_date.strftime(DATE_FORMAT)
                next_date = self._advance_date(next_date, recurring.frequency)

        if created:
            self.transactions.sort(key=lambda item: item.date)
            self.save_transactions()
        self.save_recurring_transactions()
        return created

    def _next_due_date(self, recurring: RecurringTransaction) -> date:
        if recurring.last_processed:
            start = datetime.strptime(recurring.last_processed, DATE_FORMAT).date()
            return self._advance_date(start, recurring.frequency)
        return datetime.strptime(recurring.start_date, DATE_FORMAT).date()

    def _advance_date(self, current: date, frequency: str) -> date:
        if frequency == "weekly":
            return current + timedelta(days=7)
        year = current.year + (1 if current.month == 12 else 0)
        month = 1 if current.month == 12 else current.month + 1
        last_day = pd.Timestamp(year=year, month=month, day=1).days_in_month
        day = min(current.day, last_day)
        return date(year, month, day)

    def to_dataframe(self, transactions: list[Transaction] | None = None) -> pd.DataFrame:
        items = transactions if transactions is not None else self.transactions
        if not items:
            return pd.DataFrame(
                columns=["id", "amount", "category", "transaction_type", "date", "description", "recurring_id"]
            )
        frame = pd.DataFrame([transaction.to_dict() for transaction in items])
        frame["date"] = pd.to_datetime(frame["date"])
        return frame.sort_values("date").reset_index(drop=True)

    def filter_transactions(
        self,
        *,
        category: str = "",
        transaction_type: str = "",
        keyword: str = "",
        min_amount: str = "",
        max_amount: str = "",
        date_from: str = "",
        date_to: str = "",
    ) -> list[Transaction]:
        results = self.transactions[:]
        if category:
            results = [item for item in results if item.category.lower() == category.strip().lower()]
        if transaction_type:
            results = [item for item in results if item.transaction_type == transaction_type.strip().lower()]
        if keyword:
            needle = keyword.strip().lower()
            results = [item for item in results if needle in item.description.lower() or needle in item.category.lower()]
        if min_amount:
            threshold = float(min_amount)
            results = [item for item in results if item.amount >= threshold]
        if max_amount:
            ceiling = float(max_amount)
            results = [item for item in results if item.amount <= ceiling]
        if date_from:
            start = datetime.strptime(date_from, DATE_FORMAT).date()
            results = [item for item in results if datetime.strptime(item.date, DATE_FORMAT).date() >= start]
        if date_to:
            end = datetime.strptime(date_to, DATE_FORMAT).date()
            results = [item for item in results if datetime.strptime(item.date, DATE_FORMAT).date() <= end]
        return sorted(results, key=lambda item: item.date, reverse=True)

    def spending_by_category(self) -> pd.Series:
        frame = self.to_dataframe()
        expenses = frame[frame["transaction_type"] == "expense"]
        if expenses.empty:
            return pd.Series(dtype="float64")
        return expenses.groupby("category")["amount"].sum().sort_values(ascending=False)

    def monthly_summary(self) -> pd.DataFrame:
        frame = self.to_dataframe()
        if frame.empty:
            return pd.DataFrame(columns=["income", "expense", "net"])
        monthly = (
            frame.assign(month=frame["date"].dt.to_period("M").astype(str))
            .pivot_table(index="month", columns="transaction_type", values="amount", aggfunc="sum", fill_value=0.0)
            .rename_axis(columns=None)
        )
        for column in ("income", "expense"):
            if column not in monthly:
                monthly[column] = 0.0
        monthly = monthly[["income", "expense"]]
        monthly["net"] = monthly["income"] - monthly["expense"]
        return monthly.sort_index()

    def overall_summary(self, transactions: list[Transaction] | None = None) -> dict[str, float]:
        frame = self.to_dataframe(transactions)
        if frame.empty:
            return {"income": 0.0, "expense": 0.0, "net": 0.0}
        income = frame.loc[frame["transaction_type"] == "income", "amount"].sum()
        expense = frame.loc[frame["transaction_type"] == "expense", "amount"].sum()
        return {"income": float(income), "expense": float(expense), "net": float(income - expense)}

    def month_totals(self, month: str | None = None) -> dict[str, float]:
        month = month or date.today().strftime("%Y-%m")
        monthly_transactions = [item for item in self.transactions if item.date.startswith(month)]
        summary = self.overall_summary(monthly_transactions)
        summary["savings_rate"] = 0.0 if summary["income"] == 0 else (summary["net"] / summary["income"] * 100)
        return summary

    def budget_statuses(self, month: str | None = None) -> list[dict[str, Any]]:
        month = month or date.today().strftime("%Y-%m")
        expenses = [item for item in self.transactions if item.transaction_type == "expense" and item.date.startswith(month)]
        spent_by_category: dict[str, float] = {}
        for transaction in expenses:
            spent_by_category[transaction.category] = spent_by_category.get(transaction.category, 0.0) + transaction.amount
        statuses = []
        for budget in sorted(self.budgets, key=lambda item: item.category):
            spent = spent_by_category.get(budget.category, 0.0)
            percent = (spent / budget.monthly_limit * 100) if budget.monthly_limit else 0.0
            statuses.append({
                "id": budget.id,
                "category": budget.category,
                "limit": budget.monthly_limit,
                "spent": spent,
                "remaining": budget.monthly_limit - spent,
                "percent": percent,
                "is_over": percent > 100,
                "is_close": 90 <= percent <= 100,
            })
        return statuses

    def budget_alerts(self, month: str | None = None) -> list[str]:
        alerts = []
        for status in self.budget_statuses(month):
            if status["is_over"]:
                alerts.append(f"{status['category']}: You are ${status['spent'] - status['limit']:.2f} over budget this month.")
            elif status["is_close"]:
                alerts.append(f"{status['category']}: You've used {status['percent']:.0f}% of this month's budget.")
        return alerts

    def build_category_chart(self) -> bytes | None:
        spending = self.spending_by_category()
        if spending.empty:
            return None
        figure, axis = plt.subplots(figsize=(8, 4.8))
        spending.plot(kind="bar", color="#0f766e", ax=axis)
        axis.set_title("Spending by Category")
        axis.set_xlabel("Category")
        axis.set_ylabel("Amount")
        axis.grid(axis="y", alpha=0.18)
        figure.tight_layout()
        buffer = BytesIO()
        figure.savefig(buffer, format="png", dpi=160, bbox_inches="tight")
        plt.close(figure)
        buffer.seek(0)
        return buffer.getvalue()

    def build_monthly_chart(self) -> bytes | None:
        monthly = self.monthly_summary()
        if monthly.empty:
            return None
        figure, axis = plt.subplots(figsize=(8, 4.8))
        monthly[["income", "expense", "net"]].plot(marker="o", linewidth=2.2, ax=axis, color=["#2563eb", "#dc2626", "#16a34a"])
        axis.set_title("Monthly Financial Trends")
        axis.set_xlabel("Month")
        axis.set_ylabel("Amount")
        axis.tick_params(axis="x", rotation=45)
        axis.grid(alpha=0.18)
        figure.tight_layout()
        buffer = BytesIO()
        figure.savefig(buffer, format="png", dpi=160, bbox_inches="tight")
        plt.close(figure)
        buffer.seek(0)
        return buffer.getvalue()
