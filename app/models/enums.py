from enum import StrEnum


class TemplateType(StrEnum):
    NEXT_MONTH_DEBT = "NEXT_MONTH_DEBT"
    STABLE_14_5M = "STABLE_14_5M"
    CUSTOM = "CUSTOM"


class BudgetMonthStatus(StrEnum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    CLOSED = "CLOSED"


class BudgetItemKind(StrEnum):
    FIXED = "FIXED"
    VARIABLE = "VARIABLE"
    SAVING = "SAVING"
    DEBT = "DEBT"
    BUFFER = "BUFFER"


class TransactionType(StrEnum):
    EXPENSE = "EXPENSE"
    INCOME = "INCOME"
    SAVING_TRANSFER = "SAVING_TRANSFER"
    DEBT_PAYMENT = "DEBT_PAYMENT"


class PaymentMethod(StrEnum):
    CASH = "CASH"
    BANK_TRANSFER = "BANK_TRANSFER"
    E_WALLET = "E_WALLET"
    CARD = "CARD"


class TransactionSource(StrEnum):
    MANUAL = "MANUAL"
    RECURRING = "RECURRING"
    IMPORT = "IMPORT"


class RecurringOccurrenceStatus(StrEnum):
    PENDING = "PENDING"
    PAID = "PAID"
    SKIPPED = "SKIPPED"


class DailyCheckInStatus(StrEnum):
    NO_SPEND = "NO_SPEND"


class FundAccountCode(StrEnum):
    EMERGENCY = "EMERGENCY"
    LONG_TERM_SAVING = "LONG_TERM_SAVING"
