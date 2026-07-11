from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy.orm import Session

from app.constants.budget_templates import TEMPLATES_BY_TYPE
from app.db import get_db_session
from app.models.enums import TemplateType
from app.routes.helpers import add_flash, build_context, current_user_id, validate_csrf
from app.schemas.budget import BudgetItemUpdateInput, BudgetMonthCreateInput
from app.services import recurring_service
from app.services.budget_service import (
    create_budget_item,
    get_current_or_latest_month,
    delete_budget_month,
    list_budget_months,
    seed_reference_data,
    summarize_budget_month,
    update_budget_item_amount,
    create_budget_month,
)
from app.services.errors import NotFoundError, ValidationError
from app.utils.time import local_today
from app.web import templates


router = APIRouter(prefix="/budgets", tags=["budgets"])


@router.get("", response_class=HTMLResponse)
def budgets_page(request: Request, session: Session = Depends(get_db_session)):
    user_id = current_user_id(request)
    seed_reference_data(session)
    budget_months = list_budget_months(session, user_id)
    selected_budget_month = get_current_or_latest_month(session, user_id, local_today())
    current_summary = summarize_budget_month(session, user_id, selected_budget_month.month) if selected_budget_month else None
    return templates.TemplateResponse(
        request,
        "pages/budgets.html",
        build_context(
            request,
            {
                "budget_months": budget_months,
                "current_summary": current_summary,
                "templates_by_type": TEMPLATES_BY_TYPE,
                "template_options": list(TEMPLATES_BY_TYPE.values()),
            },
        ),
    )


@router.post("")
def create_budget(
    request: Request,
    csrf_token: str = Form(...),
    month: str = Form(...),
    planned_income: str = Form(...),
    template_type: str | None = Form(default=None),
    source_month: str | None = Form(default=None),
    notes: str | None = Form(default=None),
    session: Session = Depends(get_db_session),
):
    user_id = current_user_id(request)
    try:
        validate_csrf(request, csrf_token)
        seed_reference_data(session)
        payload = BudgetMonthCreateInput(
            month=month,
            planned_income=int(planned_income),
            template_type=TemplateType(template_type) if template_type else None,
            source_month=source_month or None,
            notes=notes or None,
        )
        budget_month = create_budget_month(session, user_id, payload)
        add_flash(request, "success", f"Đã tạo ngân sách cho {budget_month.month}.")
        return RedirectResponse(url=f"/budgets/{budget_month.month}", status_code=303)
    except (ValidationError, PydanticValidationError, ValueError) as exc:
        add_flash(request, "danger", str(exc))
        return RedirectResponse(url="/budgets", status_code=303)


@router.post("/{month}/delete")
def budget_delete(
    month: str,
    request: Request,
    csrf_token: str = Form(...),
    session: Session = Depends(get_db_session),
):
    user_id = current_user_id(request)
    try:
        validate_csrf(request, csrf_token)
        deleted = delete_budget_month(session, user_id, month)
        add_flash(request, "warning", f"Đã xoá ngân sách {deleted.month}.")
    except (ValidationError, ValueError, NotFoundError) as exc:
        add_flash(request, "danger", str(exc))
    return RedirectResponse(url="/budgets", status_code=303)


@router.get("/{month}", response_class=HTMLResponse)
def budget_detail(month: str, request: Request, session: Session = Depends(get_db_session)):
    user_id = current_user_id(request)
    try:
        summary = summarize_budget_month(session, user_id, month)
        occurrences = recurring_service.list_occurrences(session, user_id, month)
        return templates.TemplateResponse(
            request,
            "pages/budget_detail.html",
            build_context(
                request,
                {
                    "summary": summary,
                    "occurrences": occurrences,
                    "budget_item_kinds": ["FIXED", "VARIABLE", "SAVING", "DEBT", "BUFFER"],
                },
            ),
        )
    except NotFoundError as exc:
        add_flash(request, "danger", str(exc))
        return RedirectResponse(url="/budgets", status_code=303)


@router.post("/{month}/items/{item_id}")
def update_budget_item(
    month: str,
    item_id: int,
    request: Request,
    csrf_token: str = Form(...),
    planned_amount: str = Form(...),
    session: Session = Depends(get_db_session),
):
    user_id = current_user_id(request)
    try:
        validate_csrf(request, csrf_token)
        update_budget_item_amount(
            session,
            user_id,
            month,
            BudgetItemUpdateInput(item_id=item_id, planned_amount=int(planned_amount)),
        )
        add_flash(request, "success", "Đã cập nhật ngân sách.")
    except (ValidationError, PydanticValidationError, ValueError) as exc:
        add_flash(request, "danger", str(exc))
    return RedirectResponse(url=f"/budgets/{month}", status_code=303)


@router.post("/{month}/items")
def add_budget_item(
    month: str,
    request: Request,
    csrf_token: str = Form(...),
    name: str = Form(...),
    planned_amount: str = Form(...),
    kind: str = Form(...),
    parent_id: str | None = Form(default=None),
    code: str | None = Form(default=None),
    session: Session = Depends(get_db_session),
):
    user_id = current_user_id(request)
    from app.schemas.budget import BudgetItemCreateInput

    try:
        validate_csrf(request, csrf_token)
        create_budget_item(
            session,
            user_id,
            month,
            BudgetItemCreateInput(
                name=name,
                planned_amount=int(planned_amount),
                kind=kind,
                parent_id=int(parent_id) if parent_id else None,
                code=code or None,
            ),
        )
        add_flash(request, "success", "Đã thêm budget item.")
    except (ValidationError, PydanticValidationError, ValueError) as exc:
        add_flash(request, "danger", str(exc))
    return RedirectResponse(url=f"/budgets/{month}", status_code=303)


@router.post("/{month}/occurrences/{occurrence_id}")
def update_occurrence(
    month: str,
    occurrence_id: int,
    request: Request,
    csrf_token: str = Form(...),
    status: str = Form(...),
    amount: str = Form(...),
    payment_method: str = Form(default="CASH"),
    note: str | None = Form(default=None),
    session: Session = Depends(get_db_session),
):
    user_id = current_user_id(request)
    from app.models.enums import PaymentMethod, RecurringOccurrenceStatus
    from app.schemas.recurring import RecurringOccurrenceUpdateInput

    try:
        validate_csrf(request, csrf_token)
        recurring_service.update_occurrence(
            session,
            user_id,
            RecurringOccurrenceUpdateInput(
                occurrence_id=occurrence_id,
                status=RecurringOccurrenceStatus(status),
                amount=int(amount),
                payment_method=PaymentMethod(payment_method),
                note=note or None,
            ),
        )
        add_flash(request, "success", "Đã cập nhật khoản định kỳ.")
    except (ValidationError, PydanticValidationError, ValueError) as exc:
        add_flash(request, "danger", str(exc))
    return RedirectResponse(url=f"/budgets/{month}", status_code=303)
