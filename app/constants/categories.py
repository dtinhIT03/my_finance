QUICK_CATEGORY_CODES = [
    "food_lunch",
    "food_tea",
    "food_breakfast",
    "food_dinner_home",
    "food_dinner_home",
    "fuel",
    "personal_fun",
]

QUICK_CATEGORY_LABELS = {
    "food_lunch": "Ăn trưa",
    "food_tea": "Trà đá",
    "food_breakfast": "Bữa sáng",
    "food_dinner_home": "Bữa tối / nấu tại nhà",
    "fuel": "Xăng xe",
    "personal_fun": "Khác",
}

FOOD_PARENT_CODE = "food"
FOOD_CHILD_CODES = {
    "food_lunch",
    "food_tea",
    "food_spices",
    "food_breakfast",
    "food_dinner_home",
    "food_fruit_gym",
}

DEFAULT_RECURRING_ITEMS = [
    ("Nhà ở gồm điện nước", 3_000_000, "housing_utilities", True),
    ("Gym", 600_000, "gym", True),
    ("Cắt tóc", 150_000, "haircut", True),
    ("Điện thoại", 100_000, "phone", True),
    ("Xăng xe", 200_000, "fuel", True),
    ("Gia vị", 100_000, "food_spices", True),
]
