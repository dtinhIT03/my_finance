from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from sqlalchemy import Select, delete, func, select
from sqlalchemy.orm import Session, selectinload

from app.constants.budget_templates import BudgetTemplate, BudgetTemplateItem, get_template
from app.constants.categories import DEFAULT_RECURRING_ITEMS
from app.models import BudgetItem, BudgetMonth, FundAccount, FundEntry, RecurringExpense, RecurringOccurrence, Transaction
from app.models.enums import (
    BudgetItemKind,
    BudgetMonthStatus,
    FundAccountCode,
    RecurringOccurrenceStatus,
    TemplateType,
    TransactionType,
)
from app.schemas.budget import BudgetItemCreateInput, BudgetItemUpdateInput, BudgetMonthCreateInput
from app.services.errors import NotFoundError, ValidationError
from app.utils.slug import slugify_code


@dataclass
class ItemSummary:
    item: BudgetItem
    actual_amount: int
    remaining_amount: int
    direct_actual_amount: int
    children: list["ItemSummary"]


@dataclass
class BudgetMonthSummary:
    budget_month: BudgetMonth
    top_level_items: list[ItemSummary]
    item_lookup: dict[int, ItemSummary]
    total_top_level_allocation: int
    total_planned_expense: int
    total_actual_expense: int
    total_variable_budget: int
    total_variable_actual: int
    unallocated_income: int
    totals_by_type: dict[TransactionType, int]


def seed_reference_data(session: Session) -> None:
    if not session.scalar(select(func.count()).select_from(RecurringExpense)):
        for name, amount, budget_item_code, enabled in DEFAULT_RECURRING_ITEMS:
            session.add(
                RecurringExpense(
                    name=name,
                    default_amount=amount,
                    budget_item_code=budget_item_code,
                    default_enabled=enabled,
                )
            )

    existing_codes = set(
        session.scalars(select(FundAccount.code)).all()
    )
    if FundAccountCode.EMERGENCY not in existing_codes:
        session.add(
            FundAccount(
                code=FundAccountCode.EMERGENCY,
                name="Quỹ khẩn cấp",
                opening_balance=0,
                minimum_target=25_000_000,
                better_target=30_000_000,
            )
        )
    if FundAccountCode.LONG_TERM_SAVING not in existing_codes:
        session.add(
            FundAccount(
                code=FundAccountCode.LONG_TERM_SAVING,
                name="Tiết kiệm / đầu tư dài hạn",
                opening_balance=0,
                minimum_target=0,
                better_target=0,
            )
        )
    session.commit()


def list_budget_months(session: Session, user_id: int) -> list[BudgetMonth]:
    return list(
        session.scalars(
            select(BudgetMonth).where(BudgetMonth.user_id == user_id).order_by(BudgetMonth.month.desc())
        )
    )


def get_budget_month(session: Session, user_id: int, month: str) -> BudgetMonth:
    budget_month = session.scalar(
        select(BudgetMonth)
        .options(selectinload(BudgetMonth.budget_items))
        .where(BudgetMonth.user_id == user_id, BudgetMonth.month == month)
    )
    if budget_month is None:
        raise NotFoundError("Không tìm thấy ngân sách tháng.")
    return budget_month


def create_budget_month(session: Session, user_id: int, data: BudgetMonthCreateInput) -> BudgetMonth:
    if session.scalar(select(BudgetMonth).where(BudgetMonth.user_id == user_id, BudgetMonth.month == data.month)):
        raise ValidationError("Tháng này đã tồn tại.")

    if data.source_month:
        source = get_budget_month(session, user_id, data.source_month)
        budget_month = BudgetMonth(
            user_id=user_id,
            month=data.month,
            planned_income=data.planned_income,
            template_type=TemplateType.CUSTOM if source.template_type is None else source.template_type,
            status=BudgetMonthStatus.ACTIVE,
            notes=data.notes or source.notes,
        )
        session.add(budget_month)
        session.flush()
        clone_items_from_existing(budget_month, source.budget_items, session)
    else:
        template_type = data.template_type or TemplateType.CUSTOM
        budget_month = BudgetMonth(
            user_id=user_id,
            month=data.month,
            planned_income=data.planned_income,
            template_type=template_type,
            status=BudgetMonthStatus.ACTIVE,
            notes=data.notes,
        )
        session.add(budget_month)
        session.flush()
        if template_type != TemplateType.CUSTOM:
            template = get_template(template_type)
            validate_template(template)
            materialize_template_items(session, budget_month, template.items)

    session.flush()
    seed_occurrences_for_month(session, budget_month)
    session.commit()
    session.refresh(budget_month)
    return budget_month


def delete_budget_month(session: Session, user_id: int, month: str) -> BudgetMonth:
    budget_month = get_budget_month(session, user_id, month)
    transaction_ids = list(
        session.scalars(select(Transaction.id).where(Transaction.budget_month_id == budget_month.id))
    )

    if transaction_ids:
        session.execute(delete(FundEntry).where(FundEntry.transaction_id.in_(transaction_ids)))

    session.execute(delete(RecurringOccurrence).where(RecurringOccurrence.budget_month_id == budget_month.id))
    session.execute(delete(Transaction).where(Transaction.budget_month_id == budget_month.id))
    session.delete(budget_month)
    session.commit()
    return budget_month


def update_budget_item_amount(session: Session, user_id: int, month: str, data: BudgetItemUpdateInput) -> BudgetMonthSummary:
    budget_month = get_budget_month(session, user_id, month)
    item = session.scalar(
        select(BudgetItem)
        .options(selectinload(BudgetItem.children))
        .where(BudgetItem.id == data.item_id, BudgetItem.budget_month_id == budget_month.id)
    )
    if item is None:
        raise NotFoundError("Không tìm thấy budget item.")

    item.planned_amount = data.planned_amount
    session.flush()
    month_items = list(session.scalars(select(BudgetItem).where(BudgetItem.budget_month_id == budget_month.id)))
    _validate_month_item_hierarchy(month_items)
    session.commit()
    return summarize_budget_month(session, user_id, month)


def create_budget_item(session: Session, user_id: int, month: str, data: BudgetItemCreateInput) -> BudgetMonthSummary:
    budget_month = get_budget_month(session, user_id, month)
    parent = None
    if data.parent_id is not None:
        parent = session.scalar(
            select(BudgetItem).where(
                BudgetItem.id == data.parent_id,
                BudgetItem.budget_month_id == budget_month.id,
            )
        )
        if parent is None:
            raise NotFoundError("Không tìm thấy mục cha.")

    kind = BudgetItemKind(data.kind)
    if parent and kind != parent.kind:
        raise ValidationError("Mục con phải cùng kind với mục cha.")

    code_base = data.code or slugify_code(data.name)
    code = code_base
    counter = 2
    existing_codes = {item.code for item in budget_month.budget_items}
    while code in existing_codes:
        code = f"{code_base}_{counter}"
        counter += 1

    sort_order = max((item.sort_order for item in budget_month.budget_items if item.parent_id == data.parent_id), default=-1) + 1
    created = BudgetItem(
        budget_month_id=budget_month.id,
        parent_id=data.parent_id,
        code=code,
        name=data.name,
        planned_amount=data.planned_amount,
        kind=kind,
        sort_order=sort_order,
    )
    session.add(created)
    session.flush()
    month_items = list(session.scalars(select(BudgetItem).where(BudgetItem.budget_month_id == budget_month.id)))
    _validate_month_item_hierarchy(month_items)
    session.commit()
    return summarize_budget_month(session, user_id, month)


def summarize_budget_month(session: Session, user_id: int, month: str) -> BudgetMonthSummary:
    budget_month = session.scalar(
        select(BudgetMonth)
        .options(selectinload(BudgetMonth.budget_items))
        .where(BudgetMonth.user_id == user_id, BudgetMonth.month == month)
    )
    if budget_month is None:
        raise NotFoundError("Không tìm thấy ngân sách tháng.")

    items = sorted(budget_month.budget_items, key=lambda value: (value.sort_order, value.id))
    transactions = list(
        session.scalars(
            select(Transaction)
            .where(Transaction.budget_month_id == budget_month.id, Transaction.deleted_at.is_(None))
        )
    )

    direct_actuals: dict[int, int] = defaultdict(int)
    totals_by_type: dict[TransactionType, int] = defaultdict(int)
    for transaction in transactions:
        direct_actuals[transaction.budget_item_id] += transaction.amount
        totals_by_type[transaction.transaction_type] += transaction.amount

    children_by_parent: dict[int | None, list[BudgetItem]] = defaultdict(list)
    for item in items:
        children_by_parent[item.parent_id].append(item)

    item_lookup: dict[int, ItemSummary] = {}

    def build_summary(node: BudgetItem) -> ItemSummary:
        child_summaries = [build_summary(child) for child in children_by_parent.get(node.id, [])]
        actual_amount = direct_actuals.get(node.id, 0) + sum(child.actual_amount for child in child_summaries)
        summary = ItemSummary(
            item=node,
            actual_amount=actual_amount,
            remaining_amount=node.planned_amount - actual_amount,
            direct_actual_amount=direct_actuals.get(node.id, 0),
            children=child_summaries,
        )
        item_lookup[node.id] = summary
        return summary

    top_level_items = [build_summary(item) for item in children_by_parent.get(None, [])]

    total_top_level_allocation = sum(item.item.planned_amount for item in top_level_items)
    total_planned_expense = sum(
        item.item.planned_amount
        for item in top_level_items
        if item.item.kind in {BudgetItemKind.FIXED, BudgetItemKind.VARIABLE, BudgetItemKind.BUFFER}
    )
    total_actual_expense = totals_by_type[TransactionType.EXPENSE]
    total_variable_budget = sum(
        item.item.planned_amount for item in top_level_items if item.item.kind == BudgetItemKind.VARIABLE
    )
    total_variable_actual = sum(
        item.actual_amount for item in top_level_items if item.item.kind == BudgetItemKind.VARIABLE
    )

    return BudgetMonthSummary(
        budget_month=budget_month,
        top_level_items=top_level_items,
        item_lookup=item_lookup,
        total_top_level_allocation=total_top_level_allocation,
        total_planned_expense=total_planned_expense,
        total_actual_expense=total_actual_expense,
        total_variable_budget=total_variable_budget,
        total_variable_actual=total_variable_actual,
        unallocated_income=budget_month.planned_income - total_top_level_allocation,
        totals_by_type=dict(totals_by_type),
    )


def get_leaf_budget_items(session: Session, user_id: int, month: str) -> list[BudgetItem]:
    budget_month = get_budget_month(session, user_id, month)
    children_parent_ids = {item.parent_id for item in budget_month.budget_items if item.parent_id is not None}
    return [item for item in budget_month.budget_items if item.id not in children_parent_ids]


def seed_occurrences_for_month(session: Session, budget_month: BudgetMonth) -> None:
    recurring_expenses = list(session.scalars(select(RecurringExpense)))
    for recurring_expense in recurring_expenses:
        session.add(
            RecurringOccurrence(
                recurring_expense_id=recurring_expense.id,
                budget_month_id=budget_month.id,
                amount=recurring_expense.default_amount,
                enabled=recurring_expense.default_enabled,
                status=RecurringOccurrenceStatus.PENDING,
            )
        )


def clone_items_from_existing(
    budget_month: BudgetMonth,
    source_items: list[BudgetItem],
    session: Session,
) -> None:
    children_by_parent: dict[int | None, list[BudgetItem]] = defaultdict(list)
    for item in sorted(source_items, key=lambda value: (value.sort_order, value.id)):
        children_by_parent[item.parent_id].append(item)

    def clone_tree(parent_id: int | None, new_parent_id: int | None) -> None:
        for item in children_by_parent.get(parent_id, []):
            cloned = BudgetItem(
                budget_month_id=budget_month.id,
                parent_id=new_parent_id,
                code=item.code,
                name=item.name,
                planned_amount=item.planned_amount,
                kind=item.kind,
                sort_order=item.sort_order,
            )
            session.add(cloned)
            session.flush()
            clone_tree(item.id, cloned.id)

    clone_tree(None, None)


def materialize_template_items(
    session: Session,
    budget_month: BudgetMonth,
    items: list[BudgetTemplateItem],
    parent_id: int | None = None,
) -> None:
    for sort_order, item in enumerate(items):
        created = BudgetItem(
            budget_month_id=budget_month.id,
            parent_id=parent_id,
            code=item.code,
            name=item.name,
            planned_amount=item.planned_amount,
            kind=item.kind,
            sort_order=sort_order,
        )
        session.add(created)
        session.flush()
        if item.children:
            materialize_template_items(session, budget_month, item.children, parent_id=created.id)


def validate_template(template: BudgetTemplate) -> None:
    for item in template.items:
        if item.children:
            child_total = sum(child.planned_amount for child in item.children)
            if child_total != item.planned_amount:
                raise ValidationError(
                    f"Tổng mục con của '{item.name}' phải bằng ngân sách mục cha."
                )


def _validate_month_item_hierarchy(items: list[BudgetItem]) -> None:
    children_by_parent: dict[int | None, list[BudgetItem]] = defaultdict(list)
    item_lookup = {item.id: item for item in items}
    for item in items:
        children_by_parent[item.parent_id].append(item)

    for item in items:
        children = children_by_parent.get(item.id, [])
        if not children:
            continue
        child_total = sum(child.planned_amount for child in children)
        if child_total > item.planned_amount:
            raise ValidationError(f"Tổng mục con của '{item.name}' đang vượt mục cha.")


def get_current_or_latest_month(session: Session, user_id: int, today: date) -> BudgetMonth | None:
    current_key = today.strftime("%Y-%m")
    current = session.scalar(select(BudgetMonth).where(BudgetMonth.user_id == user_id, BudgetMonth.month == current_key))
    if current:
        return current
    return session.scalar(select(BudgetMonth).where(BudgetMonth.user_id == user_id).order_by(BudgetMonth.month.desc()))
