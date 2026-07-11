from datetime import date as dt_date

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy.orm import Session

from app.constants.categories import QUICK_CATEGORY_CODES, QUICK_CATEGORY_LABELS
from app.db import get_db_session
from app.models.enums import PaymentMethod, TransactionSource, TransactionType
from app.routes.helpers import add_flash, build_context, current_user_id, validate_csrf
from app.schemas.transaction import TransactionInput, TransactionUpdateInput
from app.services.budget_service import get_current_or_latest_month, get_leaf_budget_items, list_budget_months
from app.services.errors import NotFoundError, ValidationError
from app.services.transaction_service import (
    create_transaction,
    get_last_manual_transaction,
    get_last_used_payment_method,
    get_transaction,
    list_transactions,
    restore_transaction,
    soft_delete_transaction,
    update_transaction,
)
from app.utils.parsing import parse_money_input
from app.utils.time import local_today
from app.web import templates


router = APIRouter(prefix="/transactions", tags=["transactions"])


def _transaction_form_context(
    session: Session,
    user_id: int,
    month: str | None = None,
    target_date: str | None = None,
) -> dict:
    today = local_today()
    effective_date = dt_date.fromisoformat(target_date) if target_date else today
    latest_month = get_current_or_latest_month(session, user_id, effective_date)
    selected_month = month or (latest_month.month if latest_month else None)
    if selected_month and not target_date and selected_month != effective_date.strftime("%Y-%m"):
        effective_date = dt_date.fromisoformat(f"{selected_month}-01")
    leaf_items = get_leaf_budget_items(session, user_id, selected_month) if selected_month else []
    quick_items = [item for item in leaf_items if item.code in QUICK_CATEGORY_CODES]
    recent_transactions = list_transactions(session, user_id, selected_month) if selected_month else []
    recent_item_ids: list[int] = []
    for transaction in recent_transactions:
        if transaction.budget_item_id not in recent_item_ids:
            recent_item_ids.append(transaction.budget_item_id)
        if len(recent_item_ids) >= 6:
            break

    recent_quick_items = [item for item in leaf_items if item.id in recent_item_ids]
    quick_item_ids = {item.id for item in recent_quick_items}
    for item in quick_items:
        if item.id not in quick_item_ids:
            recent_quick_items.append(item)
            quick_item_ids.add(item.id)
        if len(recent_quick_items) >= 8:
            break

    return {
        "selected_month": selected_month,
        "leaf_items": leaf_items,
        "quick_items": recent_quick_items,
        "quick_category_labels": QUICK_CATEGORY_LABELS,
        "default_date": effective_date,
        "default_payment_method": get_last_used_payment_method(session, user_id),
        "last_transaction": get_last_manual_transaction(session, user_id),
    }


@router.get("", response_class=HTMLResponse)
def transactions_page(
    request: Request,
    month: str | None = None,
    session: Session = Depends(get_db_session),
):
    user_id = current_user_id(request)
    return templates.TemplateResponse(
        request,
        "pages/transactions.html",
        build_context(
            request,
            {
                "budget_months": list_budget_months(session, user_id),
                "transactions": list_transactions(session, user_id, month),
                "selected_month": month,
            },
        ),
    )


@router.get("/new", response_class=HTMLResponse)
def transaction_new(
    request: Request,
    month: str | None = None,
    date: str | None = None,
    session: Session = Depends(get_db_session),
):
    user_id = current_user_id(request)
    target_date = None
    if date:
        target_date = date
    return templates.TemplateResponse(
        request,
        "pages/transaction_new.html",
        build_context(request, _transaction_form_context(session, user_id, month, target_date)),
    )


@router.post("")
def transaction_create(
    request: Request,
    csrf_token: str = Form(...),
    budget_item_id: int = Form(...),
    transaction_date: str = Form(...),
    amount: str = Form(...),
    transaction_type: str = Form(...),
    payment_method: str = Form(...),
    note: str | None = Form(default=None),
    session: Session = Depends(get_db_session),
):
    user_id = current_user_id(request)
    try:
        validate_csrf(request, csrf_token)
        payload = TransactionInput(
            budget_item_id=budget_item_id,
            transaction_date=dt_date.fromisoformat(transaction_date),
            amount=parse_money_input(amount),
            transaction_type=TransactionType(transaction_type),
            payment_method=PaymentMethod(payment_method),
            note=note or None,
        )
        created = create_transaction(session, user_id, payload)
        add_flash(request, "success", "Đã lưu giao dịch.")
        return RedirectResponse(url=f"/transactions/new?month={created.budget_month.month}", status_code=303)
    except (ValidationError, PydanticValidationError, ValueError) as exc:
        add_flash(request, "danger", str(exc))
        return RedirectResponse(url="/transactions/new", status_code=303)


@router.get("/{transaction_id}/edit", response_class=HTMLResponse)
def transaction_edit(transaction_id: int, request: Request, session: Session = Depends(get_db_session)):
    user_id = current_user_id(request)
    transaction = get_transaction(session, user_id, transaction_id)
    context = _transaction_form_context(session, user_id, transaction.budget_month.month)
    context["transaction"] = transaction
    return templates.TemplateResponse(
        request,
        "pages/transaction_edit.html",
        build_context(request, context),
    )


@router.post("/{transaction_id}/update")
def transaction_update(
    transaction_id: int,
    request: Request,
    csrf_token: str = Form(...),
    budget_item_id: int = Form(...),
    transaction_date: str = Form(...),
    amount: str = Form(...),
    transaction_type: str = Form(...),
    payment_method: str = Form(...),
    note: str | None = Form(default=None),
    session: Session = Depends(get_db_session),
):
    user_id = current_user_id(request)
    try:
        validate_csrf(request, csrf_token)
        updated = update_transaction(
            session,
            user_id,
            TransactionUpdateInput(
                transaction_id=transaction_id,
                budget_item_id=budget_item_id,
                transaction_date=dt_date.fromisoformat(transaction_date),
                amount=parse_money_input(amount),
                transaction_type=TransactionType(transaction_type),
                payment_method=PaymentMethod(payment_method),
                note=note or None,
                source=TransactionSource.MANUAL,
            ),
        )
        add_flash(request, "success", "Đã cập nhật giao dịch.")
        return RedirectResponse(url=f"/transactions?month={updated.budget_month.month}", status_code=303)
    except (ValidationError, PydanticValidationError, ValueError, NotFoundError) as exc:
        add_flash(request, "danger", str(exc))
        return RedirectResponse(url=f"/transactions/{transaction_id}/edit", status_code=303)


@router.post("/{transaction_id}/delete")
def transaction_delete(
    transaction_id: int,
    request: Request,
    csrf_token: str = Form(...),
    session: Session = Depends(get_db_session),
):
    user_id = current_user_id(request)
    try:
        validate_csrf(request, csrf_token)
        transaction = soft_delete_transaction(session, user_id, transaction_id)
        request.session["last_deleted_transaction_id"] = transaction.id
        add_flash(request, "warning", "Đã xóa mềm giao dịch. Bạn vẫn có thể hoàn tác.")
        return RedirectResponse(url=f"/transactions?month={transaction.budget_month.month}", status_code=303)
    except (ValidationError, ValueError, NotFoundError) as exc:
        add_flash(request, "danger", str(exc))
        return RedirectResponse(url="/transactions", status_code=303)


@router.post("/{transaction_id}/undo")
def transaction_restore(
    transaction_id: int,
    request: Request,
    csrf_token: str = Form(...),
    session: Session = Depends(get_db_session),
):
    user_id = current_user_id(request)
    try:
        validate_csrf(request, csrf_token)
        transaction = restore_transaction(session, user_id, transaction_id)
        if request.session.get("last_deleted_transaction_id") == transaction.id:
            request.session["last_deleted_transaction_id"] = None
        add_flash(request, "success", "Đã hoàn tác giao dịch.")
        return RedirectResponse(url=f"/transactions?month={transaction.budget_month.month}", status_code=303)
    except (ValidationError, ValueError, NotFoundError) as exc:
        add_flash(request, "danger", str(exc))
        return RedirectResponse(url="/transactions", status_code=303)


@router.post("/repeat-last")
def repeat_last_transaction(
    request: Request,
    csrf_token: str = Form(...),
    session: Session = Depends(get_db_session),
):
    user_id = current_user_id(request)
    try:
        validate_csrf(request, csrf_token)
        last = get_last_manual_transaction(session, user_id)
        if last is None:
            raise ValidationError("Chưa có giao dịch gần nhất để lặp lại.")
        created = create_transaction(
            session,
            user_id,
            TransactionInput(
                budget_item_id=last.budget_item_id,
                transaction_date=local_today(),
                amount=last.amount,
                transaction_type=last.transaction_type,
                payment_method=last.payment_method,
                note=last.note,
            ),
        )
        add_flash(request, "success", "Đã lặp lại giao dịch gần nhất.")
        return RedirectResponse(url=f"/transactions/new?month={created.budget_month.month}", status_code=303)
    except (ValidationError, PydanticValidationError, ValueError) as exc:
        add_flash(request, "danger", str(exc))
        return RedirectResponse(url="/transactions/new", status_code=303)
