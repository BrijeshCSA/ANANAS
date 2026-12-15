import time
from database import conn, cur
from utils import send, user_name
from handlers.economy import add_balance
from logger import log_punishment

CHAIN_REWARDS = {
    1:  (500,     None,             "Старт цепочки"),
    2:  (700,     None,             "День 2"),
    3:  (1000,    None,             "День 3"),
    4:  (1500,    None,             "День 4"),
    5:  (2000,    None,             "День 5"),
    6:  (3000,    None,             "День 6"),
    7:  (5000,    "ex_crown",       "Неделя подряд — 👑 Корона"),
    14: (10_000,  "ex_phoenix",     "2 недели подряд — 🔥 Перо феникса"),
    30: (50_000,  "ex_diamond_car", "Месяц подряд — 💎 Алмазная машина"),
}

MAX_CHAIN_DAY = 30


def _today() -> int:
    return int(time.time() // 86400)


def _get_chain(user_id):
    cur.execute(
        "SELECT current_day, last_claim_day, total_claimed FROM quest_chains WHERE user_id=?",
        (user_id,),
    )
    row = cur.fetchone()
    if not row:
        cur.execute(
            "INSERT INTO quest_chains (user_id, current_day, last_claim_day, total_claimed) VALUES (?,0,0,0)",
            (user_id,),
        )
        conn.commit()
        return 0, 0, 0
    return row


def _grant_exclusive(vk, user_id, item_key):
    cur.execute(
        "INSERT OR IGNORE INTO exclusive_items (user_id, item_key, granted_at) VALUES (?,?,?)",
        (user_id, item_key, int(time.time())),
    )
    cur.execute(
        "INSERT INTO inventory (user_id, item_key) VALUES (?,?)",
        (user_id, item_key),
    )
    conn.commit()

    from catalogs import SHOP_ITEMS
    item_name = SHOP_ITEMS.get(item_key, {}).get("name", item_key)
    log_punishment(
        vk,
        f"✨ ЭКСКЛЮЗИВ ВЫДАН\n"
        f"👤 Получатель: {user_name(vk, user_id)} (id{user_id})\n"
        f"🎁 Предмет: {item_name}\n"
        f"⏰ {time.strftime('%d.%m.%Y %H:%M')}"
    )


def cmd_quest(vk, msg, peer_id, from_id):
    cur_day, last_day, total = _get_chain(from_id)
    today = _today()
    can_claim = last_day < today

    lines = ["⚔️ Цепочка ежедневных квестов", ""]
    lines.append(f"📊 Ваш прогресс: {cur_day}/{MAX_CHAIN_DAY} дней подряд")
    lines.append(f"🏅 Всего пройдено: {total}")
    lines.append("")

    if can_claim:
        nxt = min(cur_day + 1, MAX_CHAIN_DAY)
        reward, item, desc = CHAIN_REWARDS.get(nxt, (500, None, "Награда"))
        lines.append(f"▶️ Следующая награда (день {nxt}): {reward}💰" + (f" + {item}" if item else ""))
        lines.append(f"   {desc}")
        lines.append("\n👉 /забратьквест")
    else:
        lines.append("⏳ Следующая награда доступна завтра в 00:00")
        lines.append("⚠️ Пропуск дня сбрасывает цепочку до 0!")

    lines.append("\n📋 Награды по дням:")
    for d in sorted(CHAIN_REWARDS):
        r, it, _ = CHAIN_REWARDS[d]
        mark = "✅" if cur_day >= d else "🔒"
        lines.append(f"  {mark} День {d}: {r}💰" + (f" + {it}" if it else ""))

    send(vk, peer_id, "\n".join(lines))


def cmd_claim_quest(vk, msg, peer_id, from_id):
    cur_day, last_day, total = _get_chain(from_id)
    today = _today()

    if last_day == today:
        return send(vk, peer_id, "⏳ Вы уже забирали награду сегодня. Возвращайтесь завтра!")

    if last_day > 0 and today - last_day > 1:
        cur_day = 0

    if cur_day >= MAX_CHAIN_DAY:
        cur.execute("UPDATE quest_chains SET current_day=0 WHERE user_id=?", (from_id,))
        conn.commit()
        return send(vk, peer_id, "🏆 Вы прошли всю цепочку! Начните заново — прогресс сброшен.")

    cur_day = min(cur_day + 1, MAX_CHAIN_DAY)
    reward, item, desc = CHAIN_REWARDS.get(cur_day, (500, None, "Награда"))

    add_balance(from_id, reward)
    if item:
        _grant_exclusive(vk, from_id, item)

    cur.execute(
        "UPDATE quest_chains SET current_day=?, last_claim_day=?, total_claimed=total_claimed+1 "
        "WHERE user_id=?",
        (cur_day, today, from_id),
    )
    conn.commit()

    msg_text = f"✅ День {cur_day} — получено {reward}💰"
    if item:
        from catalogs import SHOP_ITEMS
        msg_text += f"\n🎁 Эксклюзив: {SHOP_ITEMS[item]['name']}!"
    send(vk, peer_id, msg_text)
