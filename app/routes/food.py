from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.db import get_db_session
from app.routes.helpers import add_flash, build_context, current_user_id
from app.services.budget_service import get_current_or_latest_month
from app.services.errors import NotFoundError
from app.services.food_service import build_food_dashboard
from app.utils.time import local_today
from app.web import templates


router = APIRouter(prefix="/food", tags=["food"])


@router.get("", response_class=HTMLResponse)
def food_page(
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

    try:
        food_dashboard = build_food_dashboard(session, user_id, selected_month, today)
        return templates.TemplateResponse(
            request,
            "pages/food.html",
            build_context(
                request,
                {
                    "food": food_dashboard,
                    "selected_month": selected_month,
                },
            ),
        )
    except NotFoundError as exc:
        add_flash(request, "danger", str(exc))
        return RedirectResponse(url="/", status_code=303)
