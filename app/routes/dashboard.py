from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.db import get_db_session
from app.models.enums import TemplateType
from app.services.budget_service import get_current_or_latest_month, list_budget_months
from app.services.dashboard_service import build_dashboard
from app.services.reminder_service import build_reminder_settings_summary
from app.services.transaction_service import list_transactions
from app.utils.time import local_today
from app.web import templates
from app.routes.helpers import build_context, current_user_id


router = APIRouter()


@router.get("/", response_class=HTMLResponse)
def dashboard(
    request: Request,
    month: str | None = Query(default=None),
    session: Session = Depends(get_db_session),
):
    user_id = current_user_id(request)
    selected_month = month
    today = local_today()

    if selected_month is None:
        latest = get_current_or_latest_month(session, user_id, today)
        selected_month = latest.month if latest else None

    if selected_month is None:
        return templates.TemplateResponse(
            request,
            "pages/onboarding.html",
            build_context(
                request,
                {
                    "template_types": list(TemplateType),
                    "budget_months": [],
                    "selected_month": None,
                },
            ),
        )

    dashboard_data = build_dashboard(session, user_id, selected_month, today)
    budget_months = list_budget_months(session, user_id)
    reminder_summary = build_reminder_settings_summary(session, user_id)
    return templates.TemplateResponse(
        request,
        "pages/dashboard.html",
        build_context(
            request,
            {
                "dashboard": dashboard_data,
                "budget_months": budget_months,
                "selected_month": selected_month,
                "reminder_summary": reminder_summary,
                "recent_transactions": list_transactions(session, user_id, selected_month)[:3],
                "today": today,
            },
        ),
    )
