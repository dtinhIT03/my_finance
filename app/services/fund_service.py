import math
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BudgetMonth, FundAccount, FundEntry, Transaction
from app.models.enums import FundAccountCode


def build_funds_dashboard(session: Session, user_id: int, month: str) -> dict:
    accounts = list(session.scalars(select(FundAccount).order_by(FundAccount.id)))
    month_start = date.fromisoformat(f"{month}-01")
    month_prefix = month[:7]

    rows = []
    for account in accounts:
        entries = list(
            session.scalars(
                select(FundEntry)
                .join(Transaction, FundEntry.transaction_id == Transaction.id)
                .join(BudgetMonth, Transaction.budget_month_id == BudgetMonth.id)
                .where(FundEntry.fund_account_id == account.id, BudgetMonth.user_id == user_id)
            )
        )
        contribution_this_month = sum(
            entry.amount for entry in entries if entry.entry_date.strftime("%Y-%m") == month_prefix
        )
        current_balance = account.opening_balance + sum(entry.amount for entry in entries)
        minimum_remaining = max(account.minimum_target - current_balance, 0)
        better_remaining = max(account.better_target - current_balance, 0)

        rows.append(
            {
                "account": account,
                "contribution_this_month": contribution_this_month,
                "current_balance": current_balance,
                "minimum_progress": _build_progress(current_balance, account.minimum_target),
                "better_progress": _build_progress(current_balance, account.better_target),
                "minimum_remaining": minimum_remaining,
                "better_remaining": better_remaining,
                "months_to_minimum": _estimate_months(minimum_remaining, contribution_this_month),
                "months_to_better": _estimate_months(better_remaining, contribution_this_month),
            }
        )

    return {"rows": rows}


def _build_progress(balance: int, target: int) -> float:
    if target <= 0:
        return 1.0
    return min(balance / target, 1.0)


def _estimate_months(remaining: int, monthly_contribution: int) -> int | None:
    if remaining <= 0:
        return 0
    if monthly_contribution <= 0:
        return None
    return math.ceil(remaining / monthly_contribution)
