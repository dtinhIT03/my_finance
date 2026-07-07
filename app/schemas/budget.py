from pydantic import BaseModel, Field

from app.models.enums import TemplateType


class BudgetMonthCreateInput(BaseModel):
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    template_type: TemplateType | None = None
    planned_income: int = Field(gt=0)
    notes: str | None = None
    source_month: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}$")


class BudgetItemUpdateInput(BaseModel):
    item_id: int
    planned_amount: int = Field(ge=0)


class BudgetItemCreateInput(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    planned_amount: int = Field(ge=0)
    kind: str
    parent_id: int | None = None
    code: str | None = None
