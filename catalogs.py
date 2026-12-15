SHOP_ITEMS = {
    "phone_basic":     {"name": "📱 Кнопочный телефон", "price": 5_000,     "sell": 2_500,   "category": "phone",    "bonus": 0},
    "phone_modern":    {"name": "📱 Смартфон",          "price": 25_000,    "sell": 12_500,  "category": "phone",    "bonus": 200},
    "phone_flagship":  {"name": "📱 Флагман",           "price": 80_000,    "sell": 40_000,  "category": "phone",    "bonus": 800},
    "pc_basic":        {"name": "💻 Офисный ПК",        "price": 30_000,    "sell": 15_000,  "category": "computer", "bonus": 5},
    "pc_gaming":       {"name": "💻 Игровой ПК",        "price": 120_000,   "sell": 60_000,  "category": "computer", "bonus": 10},
    "pc_workstation":  {"name": "💻 Рабочая станция",   "price": 350_000,   "sell": 175_000, "category": "computer", "bonus": 20},
    "car_used":        {"name": "🚗 Старая машина",     "price": 50_000,    "sell": 25_000,  "category": "car"},
    "car_new":         {"name": "🚗 Новая машина",      "price": 200_000,   "sell": 100_000, "category": "car"},
    "car_sport":       {"name": "🏎️ Спорткар",          "price": 600_000,   "sell": 300_000, "category": "car"},
    "car_luxury":      {"name": "🚙 Люкс",              "price": 1_500_000, "sell": 750_000, "category": "car"},
}

EXCLUSIVE_ITEMS = {
    "ex_crown":       {"name": "👑 Корона",          "price": 0, "sell": 0, "category": "exclusive", "bonus": 0},
    "ex_phoenix":     {"name": "🔥 Перо феникса",    "price": 0, "sell": 0, "category": "exclusive", "bonus": 0},
    "ex_diamond_car": {"name": "💎 Алмазная машина", "price": 0, "sell": 0, "category": "exclusive", "bonus": 0},
    "ex_trophy":      {"name": "🏆 Кубок недели",    "price": 0, "sell": 0, "category": "exclusive", "bonus": 0},
}

SHOP_ITEMS.update(EXCLUSIVE_ITEMS)

HOUSES = {
    "small":   {"name": "🏠 Небольшой дом", "price": 100_000,   "capacity": 5,  "upgrade_price": 50_000},
    "medium":  {"name": "🏡 Средний дом",   "price": 350_000,   "capacity": 10, "upgrade_price": 150_000},
    "large":   {"name": "🏰 Большой дом",   "price": 1_000_000, "capacity": 20, "upgrade_price": 400_000},
    "mansion": {"name": "🏛️ Особняк",      "price": 3_000_000, "capacity": 50, "upgrade_price": 1_000_000},
}

BUSINESSES = {
    "cafe":    {"name": "☕ Кафе",    "price": 200_000,   "income_base": 5_000,  "income_per_level": 3_000,  "max_level": 10},
    "shop":    {"name": "🛒 Магазин", "price": 400_000,   "income_base": 10_000, "income_per_level": 6_000,  "max_level": 10},
    "factory": {"name": "🏭 Завод",    "price": 1_000_000, "income_base": 25_000, "income_per_level": 15_000, "max_level": 10},
    "bank":    {"name": "🏦 Банк",    "price": 3_000_000, "income_base": 80_000, "income_per_level": 50_000, "max_level": 10},
}

MAX_BUSINESSES = 3
MAX_BET        = 100_000
MIN_BET        = 100
