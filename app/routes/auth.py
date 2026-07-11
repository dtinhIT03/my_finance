from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.db import get_db_session
from app.routes.helpers import add_flash, build_context, validate_csrf
from app.services.auth_service import authenticate_user
from app.web import templates


router = APIRouter(tags=["auth"])


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    if request.session.get("user_id"):
        return RedirectResponse(url="/", status_code=303)
    return templates.TemplateResponse(request, "pages/login.html", build_context(request))


@router.post("/login")
def login(
    request: Request,
    csrf_token: str = Form(...),
    username: str = Form(...),
    password: str = Form(...),
    session: Session = Depends(get_db_session),
):
    try:
        validate_csrf(request, csrf_token)
        user = authenticate_user(session, username, password)
        if user is None:
            add_flash(request, "danger", "Sai tài khoản hoặc mật khẩu.")
            return RedirectResponse(url="/login", status_code=303)
        request.session["user_id"] = user.id
        request.session["username"] = user.username
        request.session["last_deleted_transaction_id"] = None
        return RedirectResponse(url="/", status_code=303)
    except ValueError as exc:
        add_flash(request, "danger", str(exc))
        return RedirectResponse(url="/login", status_code=303)


@router.post("/logout")
def logout(request: Request, csrf_token: str = Form(...)):
    try:
        validate_csrf(request, csrf_token)
    except ValueError:
        pass
    request.session.clear()
    return RedirectResponse(url="/login", status_code=303)
