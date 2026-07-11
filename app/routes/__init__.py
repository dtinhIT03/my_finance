from fastapi import APIRouter

from app.routes.auth import router as auth_router
from app.routes.budgets import router as budgets_router
from app.routes.dashboard import router as dashboard_router
from app.routes.food import router as food_router
from app.routes.funds import router as funds_router
from app.routes.reports import router as reports_router
from app.routes.settings import router as settings_router
from app.routes.transactions import router as transactions_router


router = APIRouter()
router.include_router(auth_router)
router.include_router(dashboard_router)
router.include_router(budgets_router)
router.include_router(transactions_router)
router.include_router(food_router)
router.include_router(funds_router)
router.include_router(reports_router)
router.include_router(settings_router)
