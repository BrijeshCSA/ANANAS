from database import conn, cur
from catalogs import SHOP_ITEMS, HOUSES, BUSINESSES
from utils import send
from handlers.economy import get_balance, add_balance


def cmd_shop(vk, msg, peer_id, from_id):
    send(vk, peer_id,
        "🛒 **Магазин**\n\n"
        "  /магазин техника — телефоны и ПК\n"
        "  /магазин авто — машины\n"
        "  /магазин дома — дома\n"
        "  /магазин бизнес — бизнесы\n\n"
        "Покупка: /купить <id>\n"
        "Продажа: /продать <id>\n"
        "Инвентарь: /инв"
    )


def _show_category(vk, peer_id, cat, items):
    lines = [f"🛒 Категория: {cat}", ""]
    for key, it in items.items():
        lines.append(f"  {it['name']} — {it['price']}💰 (/купить {key})")
    send(vk, peer_id, "\n".join(lines))


def cmd_shop_tech(vk, msg, peer_id, from_id):
    items = {k: v for k, v in SHOP_ITEMS.items() if v["category"] in ("phone", "computer")}
    _show_category(vk, peer_id, "📱 Техника", items)


def cmd_shop_cars(vk, msg, peer_id, from_id):
    items = {k: v for k, v in SHOP_ITEMS.items() if v["category"] == "car"}
    _show_category(vk, peer_id, "🚗 Авто", items)


def cmd_shop_houses(vk, msg, peer_id, from_id):
    lines = ["🏠 Дома:", ""]
    for key, h in HOUSES.items():
        lines.append(f"  {h['name']} — {h['price']}💰 (мест: {h['capacity']}) → /дом купить {key}")
    send(vk, peer_id, "\n".join(lines))


def cmd_shop_business(vk, msg, peer_id, from_id):
    lines = ["🏢 Бизнесы (макс. 3):", ""]
    for key, b in BUSINESSES.items():
        lines.append(
            f"  {b['name']} — {b['price']}💰 "
            f"(доход {b['income_base']}–{b['income_base'] + b['income_per_level'] * (b['max_level'] - 1)}/час)"
            f" → /бизнес купить {key}"
        )
    send(vk, peer_id, "\n".join(lines))


def cmd_buy(vk, msg, peer_id, from_id):
    parts = msg.get("text", "").split()
    if len(parts) < 2:
        return send(vk, peer_id, "Использование: /купить <id>")
    key = parts[1].lower()
    if key not in SHOP_ITEMS:
        return send(vk, peer_id, "❌ Нет такого товара. См. /магазин")
    it = SHOP_ITEMS[key]
    if it["category"] == "exclusive":
        return send(vk, peer_id, "❌ Эксклюзивные предметы нельзя купить")
    if get_balance(from_id) < it["price"]:
        return send(vk, peer_id, f"❌ Нужно {it['price']}💰, у вас {get_balance(from_id)}")
    add_balance(from_id, -it["price"])
    cur.execute("INSERT INTO inventory (user_id, item_key) VALUES (?,?)", (from_id, key))
    conn.commit()
    send(vk, peer_id, f"✅ Куплено: {it['name']} за {it['price']}💰")

    from handlers.tasks import track_event
    track_event(from_id, "buy", 1)


def cmd_sell(vk, msg, peer_id, from_id):
    parts = msg.get("text", "").split()
    if len(parts) < 2:
        return send(vk, peer_id, "Использование: /продать <id>")
    key = parts[1].lower()
    if key not in SHOP_ITEMS:
        return send(vk, peer_id, "❌ Нет такого товара")
    if SHOP_ITEMS[key].get("category") == "exclusive":
        return send(vk, peer_id, "❌ Эксклюзивные предметы нельзя продать")

    cur.execute(
        "SELECT id FROM inventory WHERE user_id=? AND item_key=? AND placed_in_house IS NULL LIMIT 1",
        (from_id, key),
    )
    inv = cur.fetchone()
    if not inv:
        return send(vk, peer_id, "❌ Нет такого предмета в инвентаре (или он в доме)")
    cur.execute("DELETE FROM inventory WHERE id=?", (inv[0],))
    add_balance(from_id, SHOP_ITEMS[key].get("sell", 0))
    conn.commit()
    send(vk, peer_id, f"💵 Продано за {SHOP_ITEMS[key].get('sell', 0)}💰")


def cmd_inventory(vk, msg, peer_id, from_id):
    cur.execute(
        "SELECT item_key, COUNT(*), SUM(CASE WHEN installed=1 THEN 1 ELSE 0 END) "
        "FROM inventory WHERE user_id=? GROUP BY item_key",
        (from_id,),
    )
    rows = cur.fetchall()
    if not rows:
        return send(vk, peer_id, "🎒 Инвентарь пуст")
    lines = ["🎒 Инвентарь:"]
    for key, total, installed in rows:
        it = SHOP_ITEMS.get(key, {})
        name = it.get("name", key)
        line = f"  {name} × {total}"
        if installed:
            line += f" (установлено: {installed})"
        lines.append(line)
    lines.append(f"\n💰 Баланс: {get_balance(from_id)}")
    send(vk, peer_id, "\n".join(lines))
