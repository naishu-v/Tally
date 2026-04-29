from __future__ import annotations

from datetime import datetime, timedelta
from io import BytesIO

import requests
from bs4 import BeautifulSoup
from flask import Flask, redirect, render_template, request, send_file, url_for

from tracker import Budget, DATE_FORMAT, ExpenseTracker, RecurringTransaction, Transaction


app = Flask(__name__)
tracker = ExpenseTracker()

VALID_VIEWS = {"dashboard", "entries", "activity"}
EXCHANGE_RATE_URL = "https://www.x-rates.com/table/?from=USD&amount=1"
EXCHANGE_RATE_CACHE_MINUTES = 30
_exchange_rate_cache: dict[str, object] = {"timestamp": None, "rates": None, "error": None}


def current_view() -> str:
    view = request.args.get("view", "dashboard")
    return view if view in VALID_VIEWS else "dashboard"


def redirect_to(view: str, *, success: str = "", error: str = "", edit: str = "", budget_edit: str = ""):
    params: dict[str, str] = {"view": view}
    if success:
        params["success"] = success
    if error:
        params["error"] = error
    if edit:
        params["edit"] = edit
    if budget_edit:
        params["budget_edit"] = budget_edit
    return redirect(url_for("index", **params))


def parse_transaction_form(form: dict[str, str]) -> Transaction:
    return Transaction(
        amount=float(form["amount"]),
        category=form["category"],
        transaction_type=form["transaction_type"],
        date=form["date"],
        description=form.get("description", ""),
    )


def parse_budget_form(form: dict[str, str]) -> Budget:
    return Budget(category=form["category"], monthly_limit=float(form["monthly_limit"]))


def parse_recurring_form(form: dict[str, str]) -> RecurringTransaction:
    return RecurringTransaction(
        amount=float(form["amount"]),
        category=form["category"],
        transaction_type=form["transaction_type"],
        start_date=form["start_date"],
        frequency=form["frequency"],
        description=form.get("description", ""),
    )


def current_filters() -> dict[str, str]:
    return {
        "category": request.args.get("category", ""),
        "transaction_type": request.args.get("transaction_type", ""),
        "keyword": request.args.get("keyword", ""),
        "min_amount": request.args.get("min_amount", ""),
        "max_amount": request.args.get("max_amount", ""),
        "date_from": request.args.get("date_from", ""),
        "date_to": request.args.get("date_to", ""),
    }


def fetch_exchange_rates() -> tuple[list[dict[str, str]], str | None]:
    now = datetime.utcnow()
    cached_at = _exchange_rate_cache["timestamp"]
    if (
        isinstance(cached_at, datetime)
        and now - cached_at < timedelta(minutes=EXCHANGE_RATE_CACHE_MINUTES)
        and _exchange_rate_cache["rates"] is not None
    ):
        return _exchange_rate_cache["rates"], _exchange_rate_cache["error"]

    try:
        response = requests.get(
            EXCHANGE_RATE_URL,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=10,
        )
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        table = soup.select_one("table.tablesorter.ratesTable")
        if table is None:
            raise ValueError("Could not find exchange rate table.")

        desired = {"Euro", "British Pound", "Japanese Yen", "Canadian Dollar", "Australian Dollar", "Swiss Franc"}
        rows: list[dict[str, str]] = []
        for row in table.select("tbody tr"):
            columns = row.find_all("td")
            if len(columns) < 2:
                continue
            currency = columns[0].get_text(" ", strip=True)
            rate = columns[1].get_text(" ", strip=True)
            if currency in desired:
                rows.append({"currency": currency, "rate": rate})

        if not rows:
            raise ValueError("No matching currency rows were parsed.")

        _exchange_rate_cache["timestamp"] = now
        _exchange_rate_cache["rates"] = rows
        _exchange_rate_cache["error"] = None
        return rows, None
    except Exception as exc:  # noqa: BLE001
        fallback = _exchange_rate_cache["rates"] if isinstance(_exchange_rate_cache["rates"], list) else []
        error_message = f"Live exchange rates are unavailable right now: {exc}"
        _exchange_rate_cache["timestamp"] = now
        _exchange_rate_cache["error"] = error_message
        return fallback, error_message


@app.get("/")
def index():
    tracker.apply_recurring_transactions()
    active_view = current_view()
    filters = current_filters()
    filtered_transactions = tracker.filter_transactions(**filters)
    totals = tracker.overall_summary(filtered_transactions)
    month_totals = tracker.month_totals()
    category_spending = tracker.spending_by_category()
    monthly_summary = tracker.monthly_summary()
    exchange_rates, exchange_rate_error = fetch_exchange_rates()
    records = tracker.to_dataframe(filtered_transactions)
    transactions = []

    if not records.empty:
        records = records.copy()
        records["date"] = records["date"].dt.strftime(DATE_FORMAT)
        transactions = records.sort_values("date", ascending=False).to_dict(orient="records")

    edit_id = request.args.get("edit", "")
    budget_edit_id = request.args.get("budget_edit", "")
    editing_transaction = tracker.get_transaction(edit_id) if edit_id else None
    editing_budget = tracker.get_budget(budget_edit_id) if budget_edit_id else None
    categories = sorted({item.category for item in tracker.transactions})

    return render_template(
        "index.html",
        app_name="Tally",
        active_view=active_view,
        totals=totals,
        month_totals=month_totals,
        transactions=transactions,
        category_spending=category_spending.to_dict(),
        monthly_summary=monthly_summary.reset_index().to_dict(orient="records"),
        budgets=tracker.budget_statuses(),
        alerts=tracker.budget_alerts(),
        recurring_transactions=tracker.recurring_transactions,
        categories=categories,
        filters=filters,
        editing_transaction=editing_transaction,
        editing_budget=editing_budget,
        exchange_rates=exchange_rates,
        exchange_rate_error=exchange_rate_error,
        error=request.args.get("error", ""),
        success=request.args.get("success", ""),
    )


@app.post("/transactions")
def add_transaction():
    try:
        tracker.add_transaction(parse_transaction_form(request.form))
        return redirect_to("entries", success="Transaction saved.")
    except (KeyError, ValueError) as error:
        return redirect_to("entries", error=str(error))


@app.post("/transactions/<transaction_id>/update")
def update_transaction(transaction_id: str):
    try:
        updated = tracker.update_transaction(transaction_id, parse_transaction_form(request.form))
        if not updated:
            raise ValueError("Transaction not found.")
        return redirect_to("activity", success="Transaction updated.")
    except (KeyError, ValueError) as error:
        return redirect_to("entries", error=str(error), edit=transaction_id)


@app.post("/transactions/<transaction_id>/delete")
def delete_transaction(transaction_id: str):
    if not tracker.delete_transaction(transaction_id):
        return redirect_to("activity", error="Transaction not found.")
    return redirect_to("activity", success="Transaction deleted.")


@app.post("/budgets")
def set_budget():
    try:
        tracker.set_budget(parse_budget_form(request.form))
        return redirect_to("dashboard", success="Budget saved.")
    except (KeyError, ValueError) as error:
        return redirect_to("dashboard", error=str(error))


@app.post("/budgets/<budget_id>/update")
def update_budget(budget_id: str):
    try:
        updated = tracker.update_budget(budget_id, parse_budget_form(request.form))
        if not updated:
            raise ValueError("Budget not found.")
        return redirect_to("dashboard", success="Budget updated.")
    except (KeyError, ValueError) as error:
        return redirect_to("dashboard", error=str(error), budget_edit=budget_id)


@app.post("/budgets/<budget_id>/delete")
def delete_budget(budget_id: str):
    if not tracker.delete_budget(budget_id):
        return redirect_to("dashboard", error="Budget not found.")
    return redirect_to("dashboard", success="Budget deleted.")


@app.post("/recurring")
def add_recurring():
    try:
        tracker.add_recurring_transaction(parse_recurring_form(request.form))
        return redirect_to("entries", success="Recurring transaction saved.")
    except (KeyError, ValueError) as error:
        return redirect_to("entries", error=str(error))


@app.get("/charts/category.png")
def category_chart():
    image = tracker.build_category_chart()
    if image is None:
        return ("No expense data available.", 404)
    return send_file(BytesIO(image), mimetype="image/png")


@app.get("/charts/monthly.png")
def monthly_chart():
    image = tracker.build_monthly_chart()
    if image is None:
        return ("No transaction data available.", 404)
    return send_file(BytesIO(image), mimetype="image/png")


if __name__ == "__main__":
    app.run(debug=True)
