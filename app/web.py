from pathlib import Path

from fastapi.templating import Jinja2Templates

from app.utils.formatting import format_currency, format_date, format_month_label


BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
templates.env.filters["currency"] = format_currency
templates.env.filters["date_vi"] = format_date
templates.env.filters["month_label"] = format_month_label
