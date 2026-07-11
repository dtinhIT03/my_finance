from calendar import monthrange
from datetime import date

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.models import BudgetItem, BudgetMonth, DailyCheckIn, Transaction
from app.models.enums import BudgetItemKind, DailyCheckInStatus, TransactionSource, TransactionType
from app.services.budget_service import BudgetMonthSummary, summarize_budget_month


def build_dashboard(session: Session, user_id: int, month: str, today: date) -> dict:
    summary = summarize_budget_month(session, user_id, month)
    actual_income = summary.budget_month.planned_income + summary.totals_by_type.get(TransactionType.INCOME, 0)
    living_spending = summary.totals_by_type.get(TransactionType.EXPENSE, 0)
    saving_contribution = summary.totals_by_type.get(TransactionType.SAVING_TRANSFER, 0)
    debt_paid = summary.totals_by_type.get(TransactionType.DEBT_PAYMENT, 0)
    cash_outflow = living_spending + saving_contribution + debt_paid
    available_cash = actual_income - cash_outflow
    health = build_variable_health(summary, today)

    return {
        "summary": summary,
        "actual_income": actual_income,
        "living_spending": living_spending,
        "saving_contribution": saving_contribution,
        "debt_paid": debt_paid,
        "cash_outflow": cash_outflow,
        "available_cash": available_cash,
        "spending_budget_remaining": summary.total_planned_expense - living_spending,
        "health": health,
        "today_status": build_today_status(session, user_id, summary.budget_month.id, today),
        "fixed_items": [item for item in summary.top_level_items if item.item.kind == BudgetItemKind.FIXED],
        "saving_items": [
            item for item in summary.top_level_items if item.item.kind == BudgetItemKind.SAVING
        ],
    }


def build_variable_health(summary: BudgetMonthSummary, today: date) -> dict:
    year, month_number = map(int, summary.budget_month.month.split("-"))
    _, days_in_month = monthrange(year, month_number)
    current_day = min(today.day, days_in_month)
    expected_variable_spending = summary.total_variable_budget * current_day / days_in_month
    actual = summary.total_variable_actual
    over_rate = 0.0
    status = "GOOD"

    if expected_variable_spending > 0:
        over_rate = (actual - expected_variable_spending) / expected_variable_spending
        if over_rate > 0.10:
            status = "BAD"
        elif over_rate > 0:
            status = "WARNING"

    return {
        "status": status,
        "expected_variable_spending": expected_variable_spending,
        "actual_variable_spending": actual,
        "over_rate": over_rate,
    }


def build_today_status(session: Session, user_id: int, budget_month_id: int, today: date) -> dict:
    manual_transactions = list(
        session.scalars(
            select(Transaction)
            .where(
                Transaction.budget_month_id == budget_month_id,
                Transaction.transaction_date == today,
                Transaction.deleted_at.is_(None),
                Transaction.source == TransactionSource.MANUAL,
            )
            .order_by(Transaction.created_at.desc())
        )
    )
    no_spend = session.scalar(
        select(DailyCheckIn).where(DailyCheckIn.user_id == user_id, DailyCheckIn.checkin_date == today)
    )

    if manual_transactions:
        total = sum(transaction.amount for transaction in manual_transactions)
        return {
            "state": "RECORDED",
            "total_amount": total,
            "count": len(manual_transactions),
            "no_spend": False,
        }
    if no_spend:
        return {
            "state": "NO_SPEND",
            "total_amount": 0,
            "count": 0,
            "no_spend": True,
        }
    return {
        "state": "MISSING",
        "total_amount": 0,
        "count": 0,
        "no_spend": False,
    }
