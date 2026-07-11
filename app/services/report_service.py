from collections import defaultdict

from sqlalchemy.orm import Session

from app.models.enums import TransactionType
from app.services.budget_service import summarize_budget_month
from app.services.transaction_service import list_transactions


def build_monthly_report(session: Session, user_id: int, month: str) -> dict:
    summary = summarize_budget_month(session, user_id, month)
    transactions = list_transactions(session, user_id, month=month)
    top_level_spend = []
    for item in summary.top_level_items:
        top_level_spend.append(
            {
                "name": item.item.name,
                "planned": item.item.planned_amount,
                "actual": item.actual_amount,
            }
        )

    subcategory_spend = []
    for item in summary.top_level_items:
        for child in item.children:
            subcategory_spend.append(
                {
                    "name": child.item.name,
                    "planned": child.item.planned_amount,
                    "actual": child.actual_amount,
                }
            )

    daily_totals = defaultdict(int)
    small_spend_total = 0
    for transaction in transactions:
        daily_totals[transaction.transaction_date] += transaction.amount
        if transaction.amount < 100_000:
            small_spend_total += transaction.amount

    average_daily_spend = (
        sum(daily_totals.values()) / len(daily_totals) if daily_totals else 0
    )

    top_transactions = sorted(transactions, key=lambda value: value.amount, reverse=True)[:5]

    actual_income = summary.budget_month.planned_income + summary.totals_by_type.get(TransactionType.INCOME, 0)
    saving_contribution = summary.totals_by_type.get(TransactionType.SAVING_TRANSFER, 0)
    saving_rate = (saving_contribution / actual_income * 100) if actual_income else 0

    return {
        "summary": summary,
        "top_level_spend": top_level_spend,
        "subcategory_spend": subcategory_spend,
        "top_transactions": top_transactions,
        "average_daily_spend": average_daily_spend,
        "small_spend_total": small_spend_total,
        "saving_contribution": saving_contribution,
        "saving_rate": saving_rate,
    }
