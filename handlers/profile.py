import re
import time
from database import cur
from utils import send, user_name
from handlers.economy import get_balance
from handlers.punish import get_global_rank, get_chat_rank
from ranks import rank_name
from catalogs import SHOP_ITEMS, HOUSES, BUSINESSES


def cmd_profile(vk, msg, peer_id, from_id):
    target = from_id
    if "reply_message" in msg:
        target = msg["reply_message"].get("from_id", from_id)
    elif len(msg.get("text", "").split()) > 1:
        m = re.search(r"\[id(\d+)\|", msg["text"])
        if m:
            target = int(m.group(1))

    name = user_name(vk, target)
    bal = get_balance(target)

    g_rank = get_global_rank(target)
    c_rank = get_chat_rank(peer_id, target) if peer_id >= 2_000_000_000 else 0
    eff = max(g_rank, c_rank)

    cur.execute(
        "SELECT item_key, COUNT(*) FROM inventory WHERE user_id=? GROUP BY item_key",
        (target,),
    )
    items = cur.fetchall()
    total_items = sum(c for _, c in items)

    cur.execute("SELECT type_key, level, capacity FROM houses WHERE owner_id=?", (target,))
    house = cur.fetchone()

    cur.execute("SELECT type_key, level FROM businesses WHERE owner_id=?", (target,))
    biz = cur.fetchall()

    cur.execute("SELECT item_key FROM exclusive_items WHERE user_id=?", (target,))
    exclusives = [r[0] for r in cur.fetchall()]

    cur.execute("SELECT current_day, total_claimed FROM quest_chains WHERE user_id=?", (target,))
    chain = cur.fetchone() or (0, 0)

    today = int(time.time() // 86400)
    cur.execute(
        "SELECT COUNT(*) FROM daily_tasks "
        "WHERE user_id=? AND day=? AND completed=1 AND claimed=0",
        (target, today),
    )
    ready_tasks = cur.fetchone()[0]

    lines = [
        "╔══════════ 👤 ПРОФИЛЬ ══════════╗",
        f"  🪪 {name}",
        f"  🆔 id{target}",
        f"  🎖️ Звание: {rank_name(eff)}",
        f"  💰 Баланс: {bal}",
        "",
        f"  🎒 Предметов: {total_items}",
    ]

    if house:
        h = HOUSES.get(house[0], {})
        lines.append(f"  🏠 {h.get('name', house[0])} (ур. {house[1]}, мест {house[2]})")
    else:
        lines.append("  🏠 Дома нет")

    if biz:
        lines.append(f"  🏢 Бизнесов: {len(biz)}")
        for tk, lvl in biz:
            b = BUSINESSES.get(tk, {})
            lines.append(f"     • {b.get('name', tk)} ур.{lvl}")
    else:
        lines.append("  🏢 Бизнесов нет")

    if exclusives:
        lines.append("")
        lines.append("  ✨ Эксклюзивы:")
        for ex in exclusives:
            lines.append(f"     • {SHOP_ITEMS.get(ex, {}).get('name', ex)}")

    lines.append("")
    lines.append(f"  ⚔️ Цепочка: {chain[0]} дн. подряд (всего {chain[1]})")
    if ready_tasks:
        lines.append(f"  📋 Готовых заданий: {ready_tasks}")
    lines.append("╚══════════════════════════════════╝")

    send(vk, peer_id, "\n".join(lines))
