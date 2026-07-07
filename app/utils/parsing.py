from datetime import date


def parse_money_input(raw: str) -> int:
    cleaned = raw.strip().replace(".", "").replace(",", "").replace(" ", "")
    if not cleaned:
        raise ValueError("Số tiền không được để trống.")
    return int(cleaned)


def month_key_from_date(value: date) -> str:
    return value.strftime("%Y-%m")
