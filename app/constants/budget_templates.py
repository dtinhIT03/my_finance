from dataclasses import dataclass, field

from app.models.enums import BudgetItemKind, TemplateType


@dataclass(frozen=True)
class BudgetTemplateItem:
    code: str
    name: str
    kind: BudgetItemKind
    planned_amount: int
    children: list["BudgetTemplateItem"] = field(default_factory=list)


@dataclass(frozen=True)
class BudgetTemplate:
    type: TemplateType
    name: str
    planned_income: int
    items: list[BudgetTemplateItem]


NEXT_MONTH_DEBT_TEMPLATE = BudgetTemplate(
    type=TemplateType.NEXT_MONTH_DEBT,
    name="Tháng 11,7 triệu có trả nợ",
    planned_income=11_700_000,
    items=[
        BudgetTemplateItem("housing_utilities", "Nhà ở gồm điện nước", BudgetItemKind.FIXED, 3_000_000),
        BudgetTemplateItem("debt_payment", "Trả nợ", BudgetItemKind.DEBT, 1_000_000),
        BudgetTemplateItem("gym", "Gym", BudgetItemKind.FIXED, 600_000),
        BudgetTemplateItem("haircut", "Cắt tóc", BudgetItemKind.FIXED, 150_000),
        BudgetTemplateItem("fuel", "Xăng xe", BudgetItemKind.FIXED, 200_000),
        BudgetTemplateItem("phone", "Điện thoại", BudgetItemKind.FIXED, 100_000),
        BudgetTemplateItem(
            "food",
            "Ăn uống",
            BudgetItemKind.VARIABLE,
            3_500_000,
            children=[
                BudgetTemplateItem("food_lunch", "Ăn trưa ngày làm việc", BudgetItemKind.VARIABLE, 1_000_000),
                BudgetTemplateItem("food_tea", "Trà đá", BudgetItemKind.VARIABLE, 400_000),
                BudgetTemplateItem("food_spices", "Gia vị", BudgetItemKind.VARIABLE, 100_000),
                BudgetTemplateItem("food_breakfast", "Bữa sáng", BudgetItemKind.VARIABLE, 500_000),
                BudgetTemplateItem("food_dinner_home", "Bữa tối / nấu tại nhà", BudgetItemKind.VARIABLE, 1_100_000),
                BudgetTemplateItem("food_fruit_gym", "Trái cây / sữa / đồ ăn gym", BudgetItemKind.VARIABLE, 400_000),
            ],
        ),
        BudgetTemplateItem("personal_fun", "Cá nhân / cafe / đi chơi", BudgetItemKind.VARIABLE, 500_000),
        BudgetTemplateItem("medical_household", "Thuốc / đồ gia dụng nhỏ", BudgetItemKind.VARIABLE, 200_000),
        BudgetTemplateItem("emergency_fund", "Quỹ khẩn cấp", BudgetItemKind.SAVING, 2_000_000),
        BudgetTemplateItem("buffer", "Dự phòng", BudgetItemKind.BUFFER, 450_000),
    ],
)

STABLE_14_5M_TEMPLATE = BudgetTemplate(
    type=TemplateType.STABLE_14_5M,
    name="Tháng ổn định 14,5 triệu",
    planned_income=14_500_000,
    items=[
        BudgetTemplateItem("housing_utilities", "Nhà ở gồm điện nước", BudgetItemKind.FIXED, 3_000_000),
        BudgetTemplateItem("gym", "Gym", BudgetItemKind.FIXED, 600_000),
        BudgetTemplateItem("haircut", "Cắt tóc", BudgetItemKind.FIXED, 150_000),
        BudgetTemplateItem("fuel", "Xăng xe", BudgetItemKind.FIXED, 200_000),
        BudgetTemplateItem("phone", "Điện thoại", BudgetItemKind.FIXED, 100_000),
        BudgetTemplateItem(
            "food",
            "Ăn uống",
            BudgetItemKind.VARIABLE,
            3_700_000,
            children=[
                BudgetTemplateItem("food_lunch", "Ăn trưa ngày làm việc", BudgetItemKind.VARIABLE, 1_000_000),
                BudgetTemplateItem("food_tea", "Trà đá", BudgetItemKind.VARIABLE, 400_000),
                BudgetTemplateItem("food_spices", "Gia vị", BudgetItemKind.VARIABLE, 100_000),
                BudgetTemplateItem("food_breakfast", "Bữa sáng", BudgetItemKind.VARIABLE, 500_000),
                BudgetTemplateItem("food_dinner_home", "Bữa tối / nấu tại nhà", BudgetItemKind.VARIABLE, 1_300_000),
                BudgetTemplateItem("food_fruit_gym", "Trái cây / sữa / đồ ăn gym", BudgetItemKind.VARIABLE, 400_000),
            ],
        ),
        BudgetTemplateItem(
            "personal_fun",
            "Cá nhân / cafe / hẹn hò / quần áo",
            BudgetItemKind.VARIABLE,
            1_300_000,
        ),
        BudgetTemplateItem("english_career", "Học tiếng Anh / sự nghiệp", BudgetItemKind.VARIABLE, 500_000),
        BudgetTemplateItem("medical_household", "Thuốc / đồ gia dụng nhỏ", BudgetItemKind.VARIABLE, 300_000),
        BudgetTemplateItem("emergency_fund", "Quỹ khẩn cấp", BudgetItemKind.SAVING, 3_000_000),
        BudgetTemplateItem("long_term_saving", "Tiết kiệm / đầu tư dài hạn", BudgetItemKind.SAVING, 1_200_000),
        BudgetTemplateItem("buffer", "Dự phòng", BudgetItemKind.BUFFER, 450_000),
    ],
)

TEMPLATES_BY_TYPE = {
    NEXT_MONTH_DEBT_TEMPLATE.type: NEXT_MONTH_DEBT_TEMPLATE,
    STABLE_14_5M_TEMPLATE.type: STABLE_14_5M_TEMPLATE,
}


def get_template(template_type: TemplateType) -> BudgetTemplate:
    return TEMPLATES_BY_TYPE[template_type]
