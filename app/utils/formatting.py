from datetime import date


def format_currency(amount: int | float) -> str:
    rounded = int(round(amount))
    return f"{rounded:,}".replace(",", ".") + " ₫"


def format_month_label(month: str) -> str:
    year, month_number = month.split("-")
    return f"Tháng {int(month_number)}/{year}"


def format_date(value: date | None) -> str:
    if value is None:
        return ""
    return value.strftime("%d/%m/%Y")
