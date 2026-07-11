from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.db import get_db_session
from app.routes.helpers import add_flash, build_context, current_user_id
from app.services.budget_service import get_current_or_latest_month, list_budget_months
from app.services.report_service import build_monthly_report
from app.utils.time import local_today
from app.web import templates


router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("", response_class=HTMLResponse)
def reports_page(
    request: Request,
    month: str | None = Query(default=None),
    session: Session = Depends(get_db_session),
):
    user_id = current_user_id(request)
    today = local_today()
    latest = get_current_or_latest_month(session, user_id, today)
    selected_month = month or (latest.month if latest else None)
    if selected_month is None:
        add_flash(request, "warning", "Bạn cần tạo tháng ngân sách trước.")
        return RedirectResponse(url="/budgets", status_code=303)
    return templates.TemplateResponse(
        request,
        "pages/reports.html",
        build_context(
            request,
            {
                "report": build_monthly_report(session, user_id, selected_month),
                "budget_months": list_budget_months(session, user_id),
                "selected_month": selected_month,
            },
        ),
    )
