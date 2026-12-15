import random
from database import cur
from catalogs import SHOP_ITEMS
from utils import send


def _get_car(from_id):
    cur.execute(
        "SELECT item_key FROM inventory WHERE user_id=? AND item_key LIKE 'car_%' "
        "AND placed_in_house IS NULL LIMIT 1",
        (from_id,),
    )
    r = cur.fetchone()
    return r[0] if r else None


def cmd_car(vk, msg, peer_id, from_id):
    parts = msg.get("text", "").lower().split()
    sub = parts[1] if len(parts) > 1 else ""
    car = _get_car(from_id)
    if not car:
        return send(vk, peer_id, "🚗 У вас нет машины. Купить: /магазин авто")
    if sub == "ехать":
        places = ["по городу", "на работу", "к друзьям", "на природу", "в магазин", "на трассу"]
        return send(vk, peer_id, f"🚗 Проехались {random.choice(places)} на {SHOP_ITEMS[car]['name']}")
    send(vk, peer_id,
        f"🚗 Ваша машина: {SHOP_ITEMS[car]['name']}\n"
        f"💰 Продать: /продать {car}\n"
        f"🛣️ Поездить: /машина ехать"
        )
