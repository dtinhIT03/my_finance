import re

import pytest
from sqlalchemy import select

from app.models import BudgetItem, BudgetMonth, FundEntry, RecurringOccurrence, Transaction, User
from app.models.enums import TransactionType
from app.services.errors import NotFoundError
from app.services.budget_service import summarize_budget_month


def login_as(test_client, username: str, password: str):
    login_page = test_client.get("/login")
    csrf_token = re.search(r'name="csrf_token" value="([^"]+)"', login_page.text).group(1)
    response = test_client.post(
        "/login",
        data={"csrf_token": csrf_token, "username": username, "password": password},
        follow_redirects=False,
    )
    assert response.status_code == 303


def get_user_id(db_session, username: str) -> int:
    user = db_session.scalar(select(User).where(User.username == username))
    assert user is not None
    return user.id


def test_create_budget_and_post_lunch_transaction_via_routes(test_client, db_session):
    login_as(test_client, "ericnguyen", "ericnguyen")
    user_id = get_user_id(db_session, "ericnguyen")
    budgets_page = test_client.get("/budgets")
    csrf_token = re.search(r'name="csrf_token" value="([^"]+)"', budgets_page.text).group(1)

    create_response = test_client.post(
        "/budgets",
        data={
            "csrf_token": csrf_token,
            "month": "2026-09",
            "planned_income": "14500000",
            "template_type": "STABLE_14_5M",
            "source_month": "",
            "notes": "",
        },
        follow_redirects=False,
    )
    assert create_response.status_code == 303
    assert create_response.headers["location"] == "/budgets/2026-09"

    transaction_page = test_client.get("/transactions/new?month=2026-09")
    transaction_csrf = re.search(r'name="csrf_token" value="([^"]+)"', transaction_page.text).group(1)
    budget_item_id = re.search(r'name="budget_item_id" value="([^"]+)"', transaction_page.text).group(1)

    create_transaction = test_client.post(
        "/transactions",
        data={
            "csrf_token": transaction_csrf,
            "budget_item_id": budget_item_id,
            "transaction_date": "2026-09-06",
            "amount": "45000",
            "transaction_type": "EXPENSE",
            "payment_method": "CASH",
            "note": "Lunch integration test",
        },
        follow_redirects=False,
    )
    assert create_transaction.status_code == 303

    summary = summarize_budget_month(db_session, user_id, "2026-09")
    food = next(node for node in summary.top_level_items if node.item.code == "food")
    lunch = next(child for child in food.children if child.item.code == "food_lunch")

    assert lunch.remaining_amount == 955_000
    assert food.remaining_amount == 3_655_000

    saving_item = db_session.scalar(
        select(BudgetItem).where(
            BudgetItem.budget_month_id == summary.budget_month.id,
            BudgetItem.code == "emergency_fund",
        )
    )
    assert saving_item is not None
    saving_response = test_client.post(
        "/transactions",
        data={
            "csrf_token": transaction_csrf,
            "budget_item_id": saving_item.id,
            "transaction_date": "2026-09-06",
            "amount": "100000",
            "transaction_type": "EXPENSE",
            "payment_method": "BANK_TRANSFER",
            "note": "Saving type auto sync test",
        },
        follow_redirects=False,
    )
    assert saving_response.status_code == 303
    saving_transaction = db_session.scalar(
        select(Transaction).where(Transaction.note == "Saving type auto sync test")
    )
    assert saving_transaction is not None
    assert saving_transaction.transaction_type == TransactionType.SAVING_TRANSFER
    assert db_session.scalar(select(FundEntry).where(FundEntry.transaction_id == saving_transaction.id)) is not None

    budget_month_id = summary.budget_month.id
    delete_page = test_client.get("/budgets/2026-09")
    delete_csrf = re.search(r'name="csrf_token" value="([^"]+)"', delete_page.text).group(1)
    delete_response = test_client.post(
        "/budgets/2026-09/delete",
        data={"csrf_token": delete_csrf},
        follow_redirects=False,
    )

    assert delete_response.status_code == 303
    assert delete_response.headers["location"] == "/budgets"
    assert db_session.scalar(select(BudgetMonth).where(BudgetMonth.month == "2026-09")) is None
    assert db_session.scalar(select(Transaction).where(Transaction.note == "Lunch integration test")) is None
    assert db_session.scalar(select(FundEntry).where(FundEntry.transaction_id == saving_transaction.id)) is None
    assert (
        db_session.scalar(select(RecurringOccurrence).where(RecurringOccurrence.budget_month_id == budget_month_id))
        is None
    )
    with pytest.raises(NotFoundError):
        summarize_budget_month(db_session, user_id, "2026-09")


def test_second_user_starts_with_empty_budget_space(test_client):
    login_as(test_client, "doanquy", "doanquy")
    dashboard = test_client.get("/", follow_redirects=False)

    assert dashboard.status_code == 200
    assert "Chưa có tháng nào" in dashboard.text
