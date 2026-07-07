import re

from app.services.budget_service import summarize_budget_month


def test_create_budget_and_post_lunch_transaction_via_routes(test_client, db_session):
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

    summary = summarize_budget_month(db_session, "2026-09")
    food = next(node for node in summary.top_level_items if node.item.code == "food")
    lunch = next(child for child in food.children if child.item.code == "food_lunch")

    assert lunch.remaining_amount == 955_000
    assert food.remaining_amount == 3_655_000
