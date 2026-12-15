import time
from database import conn, cur
from catalogs import HOUSES, SHOP_ITEMS
from utils import send
from handlers.economy import get_balance, add_balance


def _get_house(user_id):
    cur.execute("SELECT house_id, type_key, level, capacity FROM houses WHERE owner_id=?", (user_id,))
    return cur.fetchone()


def _used_slots(house_id):
    cur.execute("SELECT COUNT(*) FROM inventory WHERE placed_in_house=?", (house_id,))
    return cur.fetchone()[0]


def cmd_house(vk, msg, peer_id, from_id):
    parts = msg.get("text", "").lower().split()
    sub = parts[1] if len(parts) > 1 else ""

    if sub == "купить":    return _buy(vk, msg, peer_id, from_id, parts)
    if sub == "улучшить":  return _upgrade(vk, peer_id, from_id)
    if sub == "продать":   return _sell(vk, peer_id, from_id)
    if sub == "положить":  return _put(vk, msg, peer_id, from_id, parts)
    if sub == "взять":     return _take(vk, msg, peer_id, from_id, parts)
    return _info(vk, peer_id, from_id)


def _info(vk, peer_id, from_id):
    row = _get_house(from_id)
    if not row:
        lines = ["🏠 У вас нет дома.\n", "Доступные дома:"]
        for k, h in HOUSES.items():
            lines.append(f"  {h['name']} — {h['price']}💰 → /дом купить {k}")
        return send(vk, peer_id, "\n".join(lines))

    hid, tk, lvl, cap = row
    h = HOUSES.get(tk, {})
    used = _used_slots(hid)
    lines = [
        f"🏠 {h.get('name', tk)} (ур. {lvl})",
        f"📦 Хранилище: {used}/{cap}",
        "",
        "  /установить <item> — установить технику (даёт бонус)",
        "  /снять <item> — снять с установки",
        "  /дом положить <item> — положить в хранилище",
        "  /дом взять <item> — забрать из хранилища",
        "  /дом улучшить — +5 мест",
        "  /дом продать — вернуть 50%",
    ]
    send(vk, peer_id, "\n".join(lines))


def _buy(vk, msg, peer_id, from_id, parts):
    if _get_house(from_id):
        return send(vk, peer_id, "❌ У вас уже есть дом")
    if len(parts) < 3 or parts[2] not in HOUSES:
        return send(vk, peer_id, "Использование: /дом купить <small|medium|large|mansion>")
    h = HOUSES[parts[2]]
    if get_balance(from_id) < h["price"]:
        return send(vk, peer_id, f"❌ Нужно {h['price']}💰")
    add_balance(from_id, -h["price"])
    cur.execute(
        "INSERT INTO houses (owner_id, type_key, level, capacity, bought_at) VALUES (?,?,?,?,?)",
        (from_id, parts[2], 1, h["capacity"], int(time.time())),
    )
    conn.commit()
    send(vk, peer_id, f"✅ Куплен {h['name']} (мест: {h['capacity']})")


def _upgrade(vk, peer_id, from_id):
    row = _get_house(from_id)
    if not row:
        return send(vk, peer_id, "❌ У вас нет дома")
    hid, tk, lvl, cap = row
    cost = HOUSES[tk]["upgrade_price"] * lvl
    if get_balance(from_id) < cost:
        return send(vk, peer_id, f"❌ Улучшение стоит {cost}💰")
    add_balance(from_id, -cost)
    cur.execute("UPDATE houses SET level=level+1, capacity=capacity+5 WHERE house_id=?", (hid,))
    conn.commit()
    send(vk, peer_id, f"✅ Дом улучшен до ур. {lvl + 1}. Мест: {cap + 5}")


def _sell(vk, peer_id, from_id):
    row = _get_house(from_id)
    if not row:
        return send(vk, peer_id, "❌ У вас нет дома")
    hid, tk, lvl, cap = row
    refund = HOUSES[tk]["price"] // 2
    cur.execute("UPDATE inventory SET placed_in_house=NULL, installed=0 WHERE placed_in_house=?", (hid,))
    cur.execute("DELETE FROM houses WHERE house_id=?", (hid,))
    add_balance(from_id, refund)
    conn.commit()
    send(vk, peer_id, f"💵 Дом продан за {refund}💰 (вещи возвращены в инвентарь)")


def _put(vk, msg, peer_id, from_id, parts):
    row = _get_house(from_id)
    if not row:
        return send(vk, peer_id, "❌ У вас нет дома")
    hid, _, _, cap = row
    if len(parts) < 3:
        return send(vk, peer_id, "Использование: /дом положить <item>")
    key = parts[2]
    if _used_slots(hid) >= cap:
        return send(vk, peer_id, "❌ В хранилище нет места")
    cur.execute(
        "SELECT id FROM inventory WHERE user_id=? AND item_key=? AND placed_in_house IS NULL LIMIT 1",
        (from_id, key),
    )
    inv = cur.fetchone()
    if not inv:
        return send(vk, peer_id, "❌ Нет такого предмета в инвентаре")
    cur.execute("UPDATE inventory SET placed_in_house=?, installed=0 WHERE id=?", (hid, inv[0]))
    conn.commit()
    send(vk, peer_id, f"📦 {SHOP_ITEMS.get(key, {}).get('name', key)} убрано в хранилище")


def _take(vk, msg, peer_id, from_id, parts):
    row = _get_house(from_id)
    if not row:
        return send(vk, peer_id, "❌ У вас нет дома")
    hid = row[0]
    if len(parts) < 3:
        return send(vk, peer_id, "Использование: /дом взять <item>")
    key = parts[2]
    cur.execute(
        "SELECT id FROM inventory WHERE user_id=? AND item_key=? AND placed_in_house=? AND installed=0 LIMIT 1",
        (from_id, key, hid),
    )
    inv = cur.fetchone()
    if not inv:
        return send(vk, peer_id, "❌ В хранилище нет такого предмета (или он установлен — снять: /снять)")
    cur.execute("UPDATE inventory SET placed_in_house=NULL, installed=0 WHERE id=?", (inv[0],))
    conn.commit()
    send(vk, peer_id, f"🎒 {SHOP_ITEMS.get(key, {}).get('name', key)} возвращено в инвентарь")


def cmd_install(vk, msg, peer_id, from_id):
    row = _get_house(from_id)
    if not row:
        return send(vk, peer_id, "❌ Нужен дом, чтобы установить технику")
    hid, _, _, cap = row
    parts = msg.get("text", "").split()
    if len(parts) < 2:
        return send(vk, peer_id, "Использование: /установить <item>")
    key = parts[1].lower()
    it = SHOP_ITEMS.get(key)
    if not it:
        return send(vk, peer_id, "❌ Нет такого предмета")
    if it["category"] not in ("phone", "computer"):
        return send(vk, peer_id, "❌ Установить можно только телефон или компьютер")
    if _used_slots(hid) >= cap:
        return send(vk, peer_id, "❌ В доме нет свободного места")

    cur.execute(
        "SELECT id FROM inventory WHERE user_id=? AND item_key=? AND placed_in_house IS NULL LIMIT 1",
        (from_id, key),
    )
    inv = cur.fetchone()
    if not inv:
        return send(vk, peer_id, "❌ Нет такого предмета в инвентаре")

    cur.execute("UPDATE inventory SET placed_in_house=?, installed=1 WHERE id=?", (hid, inv[0]))
    conn.commit()
    send(vk, peer_id, f"🔌 {it['name']} установлен. Бонус: +{it.get('bonus', 0)}"
                       f"{'%' if it['category'] == 'computer' else '💰'}")


def cmd_uninstall(vk, msg, peer_id, from_id):
    parts = msg.get("text", "").split()
    if len(parts) < 2:
        return send(vk, peer_id, "Использование: /снять <item>")
    key = parts[1].lower()
    cur.execute(
        "SELECT id FROM inventory WHERE user_id=? AND item_key=? AND installed=1 LIMIT 1",
        (from_id, key),
    )
    inv = cur.fetchone()
    if not inv:
        return send(vk, peer_id, "❌ Такого предмета нет в установленных")
    cur.execute("UPDATE inventory SET installed=0 WHERE id=?", (inv[0],))
    conn.commit()
    send(vk, peer_id, f"🎒 {SHOP_ITEMS.get(key, {}).get('name', key)} снят с установки (в хранилище)")
