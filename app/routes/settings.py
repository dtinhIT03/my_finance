import csv
import io
import json
from datetime import date

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db_session
from app.models import BudgetItem, BudgetMonth, DailyCheckIn, FundAccount, FundEntry, PushSubscription, RecurringExpense, RecurringOccurrence, Transaction
from app.models.enums import DailyCheckInStatus
from app.routes.helpers import (
    add_flash,
    build_context,
    current_user_id,
    validate_csrf,
    validate_json_csrf,
    validate_same_origin,
)
from app.schemas.reminder import DailyCheckInInput, PushSubscriptionInput, ReminderPreferenceInput
from app.services.errors import ValidationError
from app.services.reminder_service import (
    build_reminder_settings_summary,
    process_due_reminders,
    record_no_spend_checkin,
    update_subscription_preferences,
    upsert_subscription,
)
from app.services.transaction_service import list_transactions
from app.utils.time import local_now, utc_now
from app.web import templates


router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_class=HTMLResponse)
def settings_page(request: Request, session: Session = Depends(get_db_session)):
    user_id = current_user_id(request)
    reminder_summary = build_reminder_settings_summary(session, user_id)
    return templates.TemplateResponse(
        request,
        "pages/settings.html",
        build_context(
            request,
            {
                "reminder_summary": reminder_summary,
                "now": local_now(),
            },
        ),
    )


@router.post("/checkins/no-spend")
def no_spend_checkin(
    request: Request,
    csrf_token: str = Form(...),
    checkin_date: str = Form(...),
    session: Session = Depends(get_db_session),
):
    user_id = current_user_id(request)
    try:
        validate_csrf(request, csrf_token)
        record_no_spend_checkin(
            session,
            user_id,
            DailyCheckInInput(
                checkin_date=date.fromisoformat(checkin_date),
                status=DailyCheckInStatus.NO_SPEND,
            ),
        )
        add_flash(request, "success", "Đã ghi nhận hôm nay không chi tiêu.")
    except (ValidationError, ValueError, PydanticValidationError) as exc:
        add_flash(request, "danger", str(exc))
    return RedirectResponse(url="/", status_code=303)


@router.post("/subscriptions")
async def save_subscription(request: Request, session: Session = Depends(get_db_session)):
    user_id = current_user_id(request)
    try:
        validate_same_origin(request)
        validate_json_csrf(request)
        payload = await request.json()
        subscription = upsert_subscription(session, user_id, PushSubscriptionInput(**payload))
        return JSONResponse(
            {
                "id": subscription.id,
                "status": "ok",
                "enabled": subscription.enabled,
                "reminder_time": subscription.reminder_time.strftime("%H:%M"),
                "timezone": subscription.timezone,
            }
        )
    except (ValueError, PydanticValidationError) as exc:
        return JSONResponse({"status": "error", "message": str(exc)}, status_code=400)


@router.post("/subscriptions/preferences")
async def save_subscription_preferences(request: Request, session: Session = Depends(get_db_session)):
    user_id = current_user_id(request)
    try:
        validate_same_origin(request)
        validate_json_csrf(request)
        payload = await request.json()
        subscription = update_subscription_preferences(session, user_id, ReminderPreferenceInput(**payload))
        return JSONResponse(
            {
                "id": subscription.id,
                "status": "ok",
                "enabled": subscription.enabled,
                "reminder_time": subscription.reminder_time.strftime("%H:%M"),
                "timezone": subscription.timezone,
            }
        )
    except (ValueError, PydanticValidationError) as exc:
        return JSONResponse({"status": "error", "message": str(exc)}, status_code=400)


@router.post("/reminders/run")
def run_reminders_now(
    request: Request,
    csrf_token: str = Form(...),
    session: Session = Depends(get_db_session),
):
    try:
        validate_csrf(request, csrf_token)
        results = process_due_reminders(session, now_utc=utc_now())
        sent_count = len([row for row in results if row.status == "sent"])
        if sent_count:
            add_flash(request, "success", f"Đã gửi {sent_count} reminder.")
        else:
            add_flash(request, "warning", "Hiện không có reminder nào đến hạn để gửi.")
    except ValueError as exc:
        add_flash(request, "danger", str(exc))
    return RedirectResponse(url="/settings", status_code=303)


@router.get("/export/json")
def export_json(request: Request, session: Session = Depends(get_db_session)):
    user_id = current_user_id(request)
    budget_month_ids = select(BudgetMonth.id).where(BudgetMonth.user_id == user_id)
    payload = {
        "schema_version": 1,
        "exported_at": local_now().isoformat(),
        "budget_months": [
            _serialize_model(row)
            for row in session.scalars(select(BudgetMonth).where(BudgetMonth.user_id == user_id))
        ],
        "budget_items": [
            _serialize_model(row)
            for row in session.scalars(select(BudgetItem).where(BudgetItem.budget_month_id.in_(budget_month_ids)))
        ],
        "transactions": [
            _serialize_model(row)
            for row in session.scalars(
                select(Transaction).join(BudgetMonth).where(BudgetMonth.user_id == user_id)
            )
        ],
        "recurring_expenses": [_serialize_model(row) for row in session.scalars(select(RecurringExpense))],
        "recurring_occurrences": [
            _serialize_model(row)
            for row in session.scalars(
                select(RecurringOccurrence).join(BudgetMonth).where(BudgetMonth.user_id == user_id)
            )
        ],
        "daily_checkins": [
            _serialize_model(row)
            for row in session.scalars(select(DailyCheckIn).where(DailyCheckIn.user_id == user_id))
        ],
        "fund_accounts": [_serialize_model(row) for row in session.scalars(select(FundAccount))],
        "fund_entries": [
            _serialize_model(row)
            for row in session.scalars(
                select(FundEntry)
                .join(Transaction, FundEntry.transaction_id == Transaction.id)
                .join(BudgetMonth, Transaction.budget_month_id == BudgetMonth.id)
                .where(BudgetMonth.user_id == user_id)
            )
        ],
        "push_subscriptions": [
            _serialize_model(row)
            for row in session.scalars(select(PushSubscription).where(PushSubscription.user_id == user_id))
        ],
    }
    content = json.dumps(payload, ensure_ascii=False, default=str, indent=2)
    return StreamingResponse(
        io.BytesIO(content.encode("utf-8")),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="finance-export.json"'},
    )


@router.get("/export/csv")
def export_csv(request: Request, session: Session = Depends(get_db_session)):
    user_id = current_user_id(request)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "month", "date", "type", "category", "amount", "payment_method", "source", "note"])
    for transaction in list_transactions(session, user_id):
        writer.writerow(
            [
                transaction.id,
                transaction.budget_month.month,
                transaction.transaction_date.isoformat(),
                transaction.transaction_type.value,
                transaction.budget_item.name,
                transaction.amount,
                transaction.payment_method.value,
                transaction.source.value,
                transaction.note or "",
            ]
        )
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode("utf-8")),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="transactions.csv"'},
    )


@router.post("/import/json")
async def import_json(
    request: Request,
    csrf_token: str = Form(...),
    file: UploadFile = File(...),
    session: Session = Depends(get_db_session),
):
    user_id = current_user_id(request)
    try:
        validate_csrf(request, csrf_token)
        raw = await file.read()
        payload = json.loads(raw)
        months = payload.get("budget_months", [])
        if not isinstance(months, list):
            raise ValidationError("File import không hợp lệ.")
        existing_months = {
            row.month for row in session.scalars(select(BudgetMonth).where(BudgetMonth.user_id == user_id))
        }
        incoming_months = {row["month"] for row in months}
        if existing_months.intersection(incoming_months):
            raise ValidationError("Import bị chặn vì phát hiện tháng bị trùng.")
        add_flash(
            request,
            "warning",
            "Import preview: file hợp lệ về mặt cơ bản, nhưng flow ghi dữ liệu đầy đủ chưa được bật để tránh nhập trùng ngoài ý muốn.",
        )
    except (ValidationError, ValueError, json.JSONDecodeError) as exc:
        add_flash(request, "danger", str(exc))
    return RedirectResponse(url="/settings", status_code=303)


def _serialize_model(row) -> dict:
    return {
        column.name: getattr(row, column.name)
        for column in row.__table__.columns
    }
