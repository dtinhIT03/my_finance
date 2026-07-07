from pydantic import BaseModel, Field

from app.models.enums import PaymentMethod, RecurringOccurrenceStatus


class RecurringOccurrenceUpdateInput(BaseModel):
    occurrence_id: int
    status: RecurringOccurrenceStatus
    amount: int = Field(gt=0)
    payment_method: PaymentMethod = PaymentMethod.CASH
    note: str | None = None
