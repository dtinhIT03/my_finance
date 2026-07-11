from datetime import date, datetime, time

from sqlalchemy import select

from app.models import BudgetItem, BudgetMonth, DailyCheckIn, PushSubscription
from app.models.enums import (
    BudgetItemKind,
    BudgetMonthStatus,
    DailyCheckInStatus,
    TemplateType,
    TransactionSource,
    TransactionType,
)
from app.schemas.budget import BudgetMonthCreateInput
from app.schemas.transaction import TransactionInput
from app.services.budget_service import create_budget_month, seed_reference_data, summarize_budget_month
from app.services.dashboard_service import build_variable_health
from app.services.reminder_service import process_due_reminders, should_send_reminder
from app.services.transaction_service import create_transaction
from app.utils.time import utc_now


def test_lunch_rollup_updates_parent_and_not_double_count(db_session, test_user):
    seed_reference_data(db_session)
    create_budget_month(
        db_session,
        test_user.id,
        BudgetMonthCreateInput(
            month="2026-07",
            planned_income=14_500_000,
            template_type=TemplateType.STABLE_14_5M,
        ),
    )
    lunch_item = db_session.scalar(select(BudgetItem).where(BudgetItem.code == "food_lunch"))

    assert lunch_item is not None

    create_transaction(
        db_session,
        test_user.id,
        TransactionInput(
            budget_item_id=lunch_item.id,
            transaction_date=date(2026, 7, 6),
            amount=45_000,
            transaction_type=TransactionType.EXPENSE,
        ),
    )

    summary = summarize_budget_month(db_session, test_user.id, "2026-07")
    lunch_summary = next(
        child
        for node in summary.top_level_items
        if node.item.code == "food"
        for child in node.children
        if child.item.code == "food_lunch"
    )
    food_summary = next(node for node in summary.top_level_items if node.item.code == "food")

    assert lunch_summary.remaining_amount == 955_000
    assert food_summary.remaining_amount == 3_655_000
    assert summary.totals_by_type[TransactionType.EXPENSE] == 45_000


def test_saving_transfer_does_not_change_living_spending(db_session, test_user):
    seed_reference_data(db_session)
    create_budget_month(
        db_session,
        test_user.id,
        BudgetMonthCreateInput(
            month="2026-07",
            planned_income=14_500_000,
            template_type=TemplateType.STABLE_14_5M,
        ),
    )
    saving_item = db_session.scalar(select(BudgetItem).where(BudgetItem.code == "emergency_fund"))
    assert saving_item is not None

    create_transaction(
        db_session,
        test_user.id,
        TransactionInput(
            budget_item_id=saving_item.id,
            transaction_date=date(2026, 7, 6),
            amount=3_000_000,
            transaction_type=TransactionType.SAVING_TRANSFER,
        ),
    )

    summary = summarize_budget_month(db_session, test_user.id, "2026-07")
    assert summary.totals_by_type[TransactionType.SAVING_TRANSFER] == 3_000_000
    assert summary.totals_by_type.get(TransactionType.EXPENSE, 0) == 0


def test_daily_reminder_ignores_recurring_and_allows_one_send(db_session):
    reminder_due = should_send_reminder(
        reminder_enabled=True,
        reminder_time=time(21, 0),
        now_local=datetime(2026, 7, 6, 21, 30),
        has_manual_transaction=False,
        has_no_spend_checkin=False,
        last_reminder_date=None,
    )
    assert reminder_due is True

    already_sent = should_send_reminder(
        reminder_enabled=True,
        reminder_time=time(21, 0),
        now_local=datetime(2026, 7, 6, 21, 30),
        has_manual_transaction=False,
        has_no_spend_checkin=False,
        last_reminder_date=date(2026, 7, 6),
    )
    assert already_sent is False


def test_budget_health_ignores_fixed_budget_spike(db_session, test_user):
    month = BudgetMonth(
        user_id=test_user.id,
        month="2026-07",
        planned_income=10_000_000,
        template_type=TemplateType.CUSTOM,
        status=BudgetMonthStatus.ACTIVE,
    )
    db_session.add(month)
    db_session.flush()
    db_session.add_all(
        [
            BudgetItem(
                budget_month_id=month.id,
                code="rent",
                name="Rent",
                planned_amount=3_000_000,
                kind=BudgetItemKind.FIXED,
                sort_order=0,
            ),
            BudgetItem(
                budget_month_id=month.id,
                code="food",
                name="Food",
                planned_amount=3_000_000,
                kind=BudgetItemKind.VARIABLE,
                sort_order=1,
            ),
        ]
    )
    db_session.commit()
    summary = summarize_budget_month(db_session, test_user.id, "2026-07")
    health = build_variable_health(summary, date(2026, 7, 1))
    assert health["actual_variable_spending"] == 0
    assert health["status"] == "GOOD"


def test_process_due_reminders_sends_when_today_only_has_recurring_transactions(db_session, test_user):
    seed_reference_data(db_session)
    create_budget_month(
        db_session,
        test_user.id,
        BudgetMonthCreateInput(
            month="2026-07",
            planned_income=14_500_000,
            template_type=TemplateType.STABLE_14_5M,
        ),
    )
    lunch_item = db_session.scalar(select(BudgetItem).where(BudgetItem.code == "food_lunch"))
    assert lunch_item is not None

    create_transaction(
        db_session,
        test_user.id,
        TransactionInput(
            budget_item_id=lunch_item.id,
            transaction_date=date(2026, 7, 6),
            amount=45_000,
            transaction_type=TransactionType.EXPENSE,
            source=TransactionSource.RECURRING,
        ),
    )
    subscription = PushSubscription(
        user_id=test_user.id,
        endpoint="https://example.com/push/1",
        p256dh="key",
        auth="auth",
        enabled=True,
        reminder_time=time(21, 0),
        timezone="Asia/Ho_Chi_Minh",
        last_reminder_date=None,
        created_at=utc_now(),
        updated_at=utc_now(),
    )
    db_session.add(subscription)
    db_session.commit()

    delivered = []

    def fake_push_sender(saved_subscription, payload):
        delivered.append((saved_subscription.endpoint, payload["date"]))

    results = process_due_reminders(
        db_session,
        now_utc=datetime(2026, 7, 6, 14, 30),
        push_sender=fake_push_sender,
    )

    assert delivered == [("https://example.com/push/1", "2026-07-06")]
    assert any(row.status == "sent" for row in results)
    db_session.refresh(subscription)
    assert subscription.last_reminder_date == date(2026, 7, 6)


def test_process_due_reminders_skips_when_no_spend_checkin_exists(db_session, test_user):
    subscription = PushSubscription(
        user_id=test_user.id,
        endpoint="https://example.com/push/2",
        p256dh="key",
        auth="auth",
        enabled=True,
        reminder_time=time(21, 0),
        timezone="Asia/Ho_Chi_Minh",
        last_reminder_date=None,
        created_at=utc_now(),
        updated_at=utc_now(),
    )
    db_session.add(subscription)
    db_session.add(
        DailyCheckIn(
            user_id=test_user.id,
            checkin_date=date(2026, 7, 6),
            status=DailyCheckInStatus.NO_SPEND,
            confirmed_at=utc_now(),
        )
    )
    db_session.commit()

    delivered = []

    def fake_push_sender(saved_subscription, payload):
        delivered.append(saved_subscription.endpoint)

    results = process_due_reminders(
        db_session,
        now_utc=datetime(2026, 7, 6, 14, 30),
        push_sender=fake_push_sender,
    )

    assert delivered == []
    assert all(row.status == "skipped" for row in results)
