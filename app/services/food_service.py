from calendar import monthrange
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BudgetMonth, Transaction
from app.constants.categories import FOOD_PARENT_CODE
from app.services.budget_service import summarize_budget_month


def build_food_dashboard(session: Session, user_id: int, month: str, today: date) -> dict | None:
    summary = summarize_budget_month(session, user_id, month)
    food_parent = next((item for item in summary.top_level_items if item.item.code == FOOD_PARENT_CODE), None)
    if food_parent is None:
        return None

    year, month_number = map(int, month.split("-"))
    _, days_in_month = monthrange(year, month_number)
    elapsed_days = min(today.day, days_in_month)
    remaining_days = max(days_in_month - elapsed_days + 1, 1)

    child_lookup = {child.item.code: child for child in food_parent.children}
    lunch = child_lookup.get("food_lunch")
    tea = child_lookup.get("food_tea")

    lunch_count = 0
    if lunch:
        lunch_count = len(
            list(
                session.scalars(
                    select(Transaction.id).where(
                        Transaction.budget_item_id == lunch.item.id,
                        Transaction.deleted_at.is_(None),
                    )
                )
            )
        )
    average_lunch_price = (lunch.direct_actual_amount / lunch_count) if lunch_count else 0
    monthly_lunch_estimate = average_lunch_price * 22 if average_lunch_price else 45_000 * 22
    average_daily_tea_price = (tea.direct_actual_amount / elapsed_days) if tea else 0
    monthly_tea_estimate = average_daily_tea_price * days_in_month
    remaining_daily_budget = food_parent.remaining_amount / remaining_days

    warnings = []
    if tea and tea.actual_amount > 450_000:
        warnings.append(("danger", "Trà đá đã vượt mức nghiêm trọng 450.000 ₫."))
    elif tea and (tea.actual_amount > 400_000 or monthly_tea_estimate > 400_000):
        warnings.append(("warning", "Trà đá đang vượt hoặc có nguy cơ vượt 400.000 ₫."))
    if average_lunch_price > 45_000:
        warnings.append(("warning", "Giá ăn trưa trung bình đang vượt 45.000 ₫."))

    mandatory_estimate = 45_000 * 22 + 15_000 * days_in_month + child_lookup.get("food_spices", food_parent).item.planned_amount
    if food_parent.item.planned_amount < mandatory_estimate:
        warnings.append(("warning", "Ngân sách ăn uống thấp hơn tổng ước tính ăn trưa + trà đá + gia vị."))
    if remaining_daily_budget < 100_000:
        warnings.append(("warning", "Ngân sách ăn còn lại mỗi ngày đang khá thấp."))

    return {
        "summary": summary,
        "food_parent": food_parent,
        "daily_food_budget": food_parent.item.planned_amount / days_in_month,
        "remaining_daily_food_budget": remaining_daily_budget,
        "average_lunch_price": average_lunch_price,
        "lunch_transaction_count": lunch_count,
        "monthly_lunch_estimate": monthly_lunch_estimate,
        "monthly_tea_estimate": monthly_tea_estimate,
        "warnings": warnings,
    }
