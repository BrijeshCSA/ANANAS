import time
from database import conn, cur
from catalogs import BUSINESSES, MAX_BUSINESSES
from utils import send
from handlers.economy import get_balance, add_balance, get_installed_bonus


def cmd_business(vk, msg, peer_id, from_id):
    parts = msg.get("text", "").lower().split()
    sub = parts[1] if len(parts) > 1 else ""
    if sub == "купить":   return _buy(vk, msg, peer_id, from_id, parts)
    if sub == "собрать":  return _collect(vk, peer_id, from_id)
    if sub == "улучшить": return _upgrade(vk, peer_id, from_id, parts)
    if sub == "продать":  return _sell(vk, peer_id, from_id, parts)
    return _info(vk, peer_id, from_id)


def _info(vk, peer_id, from_id):
    cur.execute("SELECT biz_id, type_key, level, last_collect FROM businesses WHERE owner_id=?", (from_id,))
    rows = cur.fetchall()
    if not rows:
        lines = ["🏢 У вас нет бизнеса.\n", "Доступные:"]
        for k, b in BUSINESSES.items():
            lines.append(f"  {b['name']} — {b['price']}💰 → /бизнес купить {k}")
        return send(vk, peer_id, "\n".join(lines))

    now = int(time.time())
    lines = ["🏢 Ваши бизнесы:"]
    for biz_id, tk, lvl, last in rows:
        b = BUSINESSES[tk]
        income = b["income_base"] + (lvl - 1) * b["income_per_level"]
        hours = min(24, (now - last) // 3600)
        ready = income * hours
        lines.append(f"  {b['name']} ур.{lvl} — {income}💰/ч (накоплено: {ready}💰)")
    lines.append("\n  /бизнес собрать — забрать доход")
    lines.append("  /бизнес улучшить <id> — повысить уровень")
    lines.append("  /бизнес продать <id> — продать бизнес")
    send(vk, peer_id, "\n".join(lines))


def _buy(vk, msg, peer_id, from_id, parts):
    cur.execute("SELECT COUNT(*) FROM businesses WHERE owner_id=?", (from_id,))
    if cur.fetchone()[0] >= MAX_BUSINESSES:
        return send(vk, peer_id, f"❌ Максимум {MAX_BUSINESSES} бизнесов")
    if len(parts) < 3 or parts[2] not in BUSINESSES:
        return send(vk, peer_id, "Использование: /бизнес купить <cafe|shop|factory|bank>")
    b = BUSINESSES[parts[2]]
    if get_balance(from_id) < b["price"]:
        return send(vk, peer_id, f"❌ Нужно {b['price']}💰")
    add_balance(from_id, -b["price"])
    cur.execute(
        "INSERT INTO businesses (owner_id, type_key, level, last_collect, bought_at) VALUES (?,?,1,?,?)",
        (from_id, parts[2], int(time.time()), int(time.time())),
    )
    conn.commit()
    send(vk, peer_id, f"✅ Куплен бизнес: {b['name']}")


def _collect(vk, peer_id, from_id):
    cur.execute("SELECT biz_id, type_key, level, last_collect FROM businesses WHERE owner_id=?", (from_id,))
    rows = cur.fetchall()
    if not rows:
        return send(vk, peer_id, "❌ У вас нет бизнеса")

    computer_bonus = get_installed_bonus(from_id, "computer")
    multiplier = 1 + computer_bonus / 100
    now = int(time.time())
    total = 0

    for biz_id, tk, lvl, last in rows:
        b = BUSINESSES[tk]
        income = b["income_base"] + (lvl - 1) * b["income_per_level"]
        hours = min(24, (now - last) // 3600)
        if hours <= 0:
            continue
        total += int(income * hours * multiplier)
        cur.execute("UPDATE businesses SET last_collect=? WHERE biz_id=?", (now, biz_id))

    if total == 0:
        return send(vk, peer_id, "⏳ Доход ещё не накопился (нужен хотя бы 1 час)")

    add_balance(from_id, total)
    conn.commit()
    extra = f" (ПК: +{computer_bonus}%)" if computer_bonus else ""
    send(vk, peer_id, f"💵 Собрано {total}💰{extra}")

    from handlers.tasks import track_event
    track_event(from_id, "biz_collect", 1)


def _upgrade(vk, peer_id, from_id, parts):
    if len(parts) < 3:
        return send(vk, peer_id, "Использование: /бизнес улучшить <cafe|shop|factory|bank>")
    tk = parts[2]
    cur.execute(
        "SELECT biz_id, level FROM businesses WHERE owner_id=? AND type_key=? LIMIT 1",
        (from_id, tk),
    )
    row = cur.fetchone()
    if not row:
        return send(vk, peer_id, "❌ У вас нет такого бизнеса")
    biz_id, lvl = row
    b = BUSINESSES[tk]
    if lvl >= b["max_level"]:
        return send(vk, peer_id, "❌ Максимальный уровень")
    cost = b["price"] * lvl // 2
    if get_balance(from_id) < cost:
        return send(vk, peer_id, f"❌ Улучшение стоит {cost}💰")
    add_balance(from_id, -cost)
    cur.execute("UPDATE businesses SET level=level+1 WHERE biz_id=?", (biz_id,))
    conn.commit()
    send(vk, peer_id, f"✅ {b['name']} → ур.{lvl + 1}")


def _sell(vk, peer_id, from_id, parts):
    if len(parts) < 3:
        return send(vk, peer_id, "Использование: /бизнес продать <cafe|shop|factory|bank>")
    tk = parts[2]
    cur.execute(
        "SELECT biz_id, level FROM businesses WHERE owner_id=? AND type_key=? LIMIT 1",
        (from_id, tk),
    )
    row = cur.fetchone()
    if not row:
        return send(vk, peer_id, "❌ У вас нет такого бизнеса")
    biz_id, lvl = row
    refund = BUSINESSES[tk]["price"] // 2 + (lvl - 1) * (BUSINESSES[tk]["price"] // 4)
    cur.execute("DELETE FROM businesses WHERE biz_id=?", (biz_id,))
    add_balance(from_id, refund)
    conn.commit()
    send(vk, peer_id, f"💵 Бизнес продан за {refund}💰")
