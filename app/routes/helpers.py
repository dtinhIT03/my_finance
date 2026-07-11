import secrets
from collections.abc import Mapping
from urllib.parse import urlparse

from fastapi import Request


def get_csrf_token(request: Request) -> str:
    token = request.session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(24)
        request.session["csrf_token"] = token
    return token


def validate_csrf(request: Request, submitted_token: str) -> None:
    expected = request.session.get("csrf_token")
    if not expected or submitted_token != expected:
        raise ValueError("CSRF token không hợp lệ.")


def validate_json_csrf(request: Request) -> None:
    submitted_token = request.headers.get("x-csrf-token", "")
    validate_csrf(request, submitted_token)


def validate_same_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if not origin:
        return
    expected = urlparse(str(request.base_url))
    actual = urlparse(origin)
    if actual.scheme != expected.scheme or actual.netloc != expected.netloc:
        raise ValueError("Origin không hợp lệ.")


def add_flash(request: Request, level: str, message: str) -> None:
    queue = request.session.get("flash_messages", [])
    queue.append({"level": level, "message": message})
    request.session["flash_messages"] = queue


def current_user_id(request: Request) -> int:
    return int(request.session["user_id"])


def pop_flashes(request: Request) -> list[dict[str, str]]:
    flashes = request.session.get("flash_messages", [])
    request.session["flash_messages"] = []
    return flashes


def build_context(request: Request, extra: Mapping | None = None) -> dict:
    context = {
        "request": request,
        "csrf_token": get_csrf_token(request),
        "flash_messages": pop_flashes(request),
        "active_path": request.url.path,
        "last_deleted_transaction_id": request.session.get("last_deleted_transaction_id"),
        "current_username": request.session.get("username"),
    }
    if extra:
        context.update(extra)
    return context
