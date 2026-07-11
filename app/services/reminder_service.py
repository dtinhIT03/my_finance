import json
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

from pywebpush import WebPushException, webpush
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import BudgetMonth, DailyCheckIn, PushSubscription, Transaction
from app.models.enums import DailyCheckInStatus, TransactionSource
from app.schemas.reminder import DailyCheckInInput, PushSubscriptionInput, ReminderPreferenceInput
from app.utils.time import utc_now


REMINDER_MESSAGE = "Hôm nay bạn chưa ghi nhận chi tiêu. Có khoản nào bị bỏ sót không?"


@dataclass
class ReminderDispatchResult:
    subscription_id: int
    status: str
    detail: str | None = None


def record_no_spend_checkin(session: Session, user_id: int, data: DailyCheckInInput) -> DailyCheckIn:
    checkin = session.scalar(
        select(DailyCheckIn).where(DailyCheckIn.user_id == user_id, DailyCheckIn.checkin_date == data.checkin_date)
    )
    if checkin is None:
        checkin = DailyCheckIn(
            user_id=user_id,
            checkin_date=data.checkin_date,
            status=data.status,
            confirmed_at=utc_now(),
        )
        session.add(checkin)
    else:
        checkin.status = data.status
        checkin.confirmed_at = utc_now()
    session.commit()
    return checkin


def upsert_subscription(session: Session, user_id: int, data: PushSubscriptionInput) -> PushSubscription:
    subscription = session.scalar(select(PushSubscription).where(PushSubscription.endpoint == data.endpoint))
    now = utc_now()
    if subscription is None:
        subscription = PushSubscription(
            user_id=user_id,
            endpoint=data.endpoint,
            p256dh=data.p256dh,
            auth=data.auth,
            enabled=data.enabled,
            reminder_time=data.reminder_time,
            timezone=data.timezone,
            created_at=now,
            updated_at=now,
        )
        session.add(subscription)
    else:
        subscription.user_id = user_id
        subscription.p256dh = data.p256dh
        subscription.auth = data.auth
        subscription.enabled = data.enabled
        subscription.reminder_time = data.reminder_time
        subscription.timezone = data.timezone
        subscription.updated_at = now
    session.commit()
    return subscription


def update_subscription_preferences(session: Session, user_id: int, data: ReminderPreferenceInput) -> PushSubscription:
    subscription = session.scalar(
        select(PushSubscription).where(PushSubscription.user_id == user_id, PushSubscription.endpoint == data.endpoint)
    )
    if subscription is None:
        raise ValueError("Thiết bị này chưa subscribe push notification.")
    subscription.enabled = data.enabled
    subscription.reminder_time = data.reminder_time
    subscription.timezone = data.timezone
    subscription.updated_at = utc_now()
    session.commit()
    return subscription


def should_send_reminder(
    reminder_enabled: bool,
    reminder_time: time,
    now_local: datetime,
    has_manual_transaction: bool,
    has_no_spend_checkin: bool,
    last_reminder_date: date | None,
) -> bool:
    if not reminder_enabled:
        return False
    if now_local.time() < reminder_time:
        return False
    if has_manual_transaction or has_no_spend_checkin:
        return False
    if last_reminder_date == now_local.date():
        return False
    return True


def due_subscriptions(session: Session, today: date) -> list[PushSubscription]:
    return list(session.scalars(select(PushSubscription).where(PushSubscription.enabled.is_(True))))


def has_manual_transaction_for_day(session: Session, user_id: int, day: date) -> bool:
    return session.scalar(
        select(Transaction.id).join(BudgetMonth).where(
            BudgetMonth.user_id == user_id,
            Transaction.transaction_date == day,
            Transaction.deleted_at.is_(None),
            Transaction.source == TransactionSource.MANUAL,
        )
    ) is not None


def has_no_spend_checkin_for_day(session: Session, user_id: int, day: date) -> bool:
    return session.scalar(
        select(DailyCheckIn.id).where(DailyCheckIn.user_id == user_id, DailyCheckIn.checkin_date == day)
    ) is not None


def reminder_delivery_configured() -> bool:
    settings = get_settings()
    return bool(
        settings.vapid_public_key
        and settings.vapid_private_key
        and settings.vapid_claims_email
    )


def build_reminder_payload(target_date: date) -> dict:
    month_key = target_date.strftime("%Y-%m")
    return {
        "title": "Nhắc ghi chi tiêu",
        "body": REMINDER_MESSAGE,
        "url": f"/transactions/new?month={month_key}&date={target_date.isoformat()}",
        "tag": f"daily-reminder-{target_date.isoformat()}",
        "date": target_date.isoformat(),
        "month": month_key,
    }


def send_push_notification(subscription: PushSubscription, payload: dict) -> None:
    settings = get_settings()
    webpush(
        subscription_info={
            "endpoint": subscription.endpoint,
            "keys": {
                "p256dh": subscription.p256dh,
                "auth": subscription.auth,
            },
        },
        data=json.dumps(payload),
        vapid_private_key=settings.vapid_private_key,
        vapid_claims={"sub": f"mailto:{settings.vapid_claims_email}"},
    )


def process_due_reminders(
    session: Session,
    now_utc: datetime | None = None,
    push_sender=send_push_notification,
) -> list[ReminderDispatchResult]:
    if push_sender is send_push_notification and not reminder_delivery_configured():
        raise ValueError("Server chưa cấu hình đủ VAPID key để gửi Web Push.")

    now_utc = now_utc or utc_now()
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=UTC)
    results: list[ReminderDispatchResult] = []
    mutated = False

    for subscription in due_subscriptions(session, now_utc.date()):
        timezone = ZoneInfo(subscription.timezone or get_settings().timezone)
        now_local = now_utc.astimezone(timezone)
        target_day = now_local.date()

        if not should_send_reminder(
            reminder_enabled=subscription.enabled,
            reminder_time=subscription.reminder_time,
            now_local=now_local,
            has_manual_transaction=has_manual_transaction_for_day(session, subscription.user_id, target_day),
            has_no_spend_checkin=has_no_spend_checkin_for_day(session, subscription.user_id, target_day),
            last_reminder_date=subscription.last_reminder_date,
        ):
            results.append(ReminderDispatchResult(subscription.id, "skipped"))
            continue

        try:
            push_sender(subscription, build_reminder_payload(target_day))
            subscription.last_reminder_date = target_day
            subscription.updated_at = utc_now()
            mutated = True
            results.append(ReminderDispatchResult(subscription.id, "sent"))
        except WebPushException as exc:
            status_code = getattr(getattr(exc, "response", None), "status_code", None)
            if status_code in {404, 410}:
                subscription.enabled = False
                subscription.updated_at = utc_now()
                mutated = True
                results.append(
                    ReminderDispatchResult(subscription.id, "disabled", f"subscription expired ({status_code})")
                )
            else:
                results.append(ReminderDispatchResult(subscription.id, "error", str(exc)))

    if mutated:
        session.commit()
    return results


def build_reminder_settings_summary(session: Session, user_id: int) -> dict:
    settings = get_settings()
    subscriptions = list(
        session.scalars(
            select(PushSubscription).order_by(PushSubscription.updated_at.desc(), PushSubscription.id.desc())
            .where(PushSubscription.user_id == user_id)
        )
    )
    enabled_subscriptions = [subscription for subscription in subscriptions if subscription.enabled]

    return {
        "subscriptions": subscriptions,
        "subscription_count": len(subscriptions),
        "enabled_count": len(enabled_subscriptions),
        "push_configured": reminder_delivery_configured(),
        "default_reminder_time": settings.default_reminder_time,
        "vapid_public_key": settings.vapid_public_key,
    }
