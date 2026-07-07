from datetime import date

from pydantic import BaseModel, Field

from app.models.enums import PaymentMethod, TransactionSource, TransactionType


class TransactionInput(BaseModel):
    budget_item_id: int
    transaction_date: date
    amount: int = Field(gt=0)
    transaction_type: TransactionType
    payment_method: PaymentMethod = PaymentMethod.CASH
    source: TransactionSource = TransactionSource.MANUAL
    note: str | None = None
    recurring_occurrence_id: int | None = None


class TransactionUpdateInput(TransactionInput):
    transaction_id: int
