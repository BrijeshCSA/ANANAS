from database import conn, cur
from ranks import RANKS, rank_name, rank_from_name
from utils import send, parse_args, user_name
from handlers.punish import (
    get_chat_rank, set_chat_rank, get_global_rank, effective_rank,
)

PAGE_SIZE = 15


def _page(rows, page):
    total = max(1, (len(rows) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(page, total - 1))
    return rows[page * PAGE_SIZE:(page + 1) * PAGE_SIZE], page, total


def cmd_staff(vk, msg, peer_id, from_id):
    cur.execute(
        "SELECT user_id, rank FROM chat_members WHERE peer_id=? AND rank > 0 ORDER BY rank DESC",
        (peer_id,),
    )
    rows = cur.fetchall()
    if not rows:
        return send(vk, peer_id, "👥 В этой беседе нет администрации")
    chunk, page, total = _page(rows, 0)
    lines = [f"👥 Состав администрации (стр. {page + 1}/{total})"]
    for uid, rank in chunk:
        lines.append(f"  {rank_name(rank)} — {user_name(vk, uid)}")
    send(vk, peer_id, "\n".join(lines))


def cmd_gstaff(vk, msg, peer_id, from_id):
    cur.execute("SELECT user_id, global_rank FROM users WHERE global_rank > 0 ORDER BY global_rank DESC")
    rows = cur.fetchall()
    if not rows:
        return send(vk, peer_id, "👥 Глобальный состав пуст")
    chunk, page, total = _page(rows, 0)
    lines = [f"👥 Глобальный состав (стр. {page + 1}/{total})"]
    for uid, rank in chunk:
        lines.append(f"  {rank_name(rank)} — {user_name(vk, uid)}")
    send(vk, peer_id, "\n".join(lines))


def cmd_roles(vk, msg, peer_id, from_id):
    lines = ["📋 Список званий:"]
    for r, name in sorted(RANKS.items()):
        lines.append(f"  {r:>3} — {name}")
    send(vk, peer_id, "\n".join(lines))


def cmd_grole(vk, msg, peer_id, from_id):
    if get_global_rank(from_id) < 90:
        return send(vk, peer_id, "⛔ Требуется Зам. Владельца+ (90)")
    p = parse_args(msg, with_target=True)
    if not p["target"]:
        return send(vk, peer_id, "❌ Укажите пользователя")
    if not p["args"]:
        return send(vk, peer_id, "Использование: /grole @user <звание>")
    role = rank_from_name(p["args"][0])
    if role is None:
        return send(vk, peer_id, "❌ Неизвестное звание. См. /roles")
    if get_global_rank(from_id) <= get_global_rank(p["target"]):
        return send(vk, peer_id, "⛔ Нельзя изменить равного или высшего")
    cur.execute(
        "INSERT INTO users (user_id, global_rank) VALUES (?,?) "
        "ON CONFLICT(user_id) DO UPDATE SET global_rank=excluded.global_rank",
        (p["target"], role),
    )
    conn.commit()
    send(vk, peer_id, f"✅ {user_name(vk, p['target'])} → «{rank_name(role)}»\n🛡️ Выдал: {user_name(vk, from_id)}")


def cmd_set_chat_rank(vk, msg, peer_id, from_id):
    if get_chat_rank(peer_id, from_id) < 50 and get_global_rank(from_id) < 90:
        return send(vk, peer_id, "⛔ Требуется Админ+ в беседе (50)")
    p = parse_args(msg, with_target=True)
    if not p["target"] or not p["args"]:
        return send(vk, peer_id, "Использование: /setrank @user <звание>")
    role = rank_from_name(p["args"][0])
    if role is None:
        return send(vk, peer_id, "❌ Неизвестное звание")
    if effective_rank(peer_id, from_id) <= effective_rank(peer_id, p["target"]):
        return send(vk, peer_id, "⛔ Нельзя изменить равного или высшего")
    set_chat_rank(peer_id, p["target"], role)
    send(vk, peer_id, f"✅ {user_name(vk, p['target'])} → {rank_name(role)} (в этой беседе)")


def cmd_bind_chat(vk, msg, peer_id, from_id):
    if peer_id < 2_000_000_000:
        return send(vk, peer_id, "❌ Эта команда только для групповой беседы")

    cur.execute("SELECT owner_id FROM chats WHERE peer_id=?", (peer_id,))
    row = cur.fetchone()
    current_owner = row[0] if row else None

    actor_rank = effective_rank(peer_id, from_id)
    if current_owner and current_owner != from_id and actor_rank < 90:
        return send(vk, peer_id, "⛔ Беседа уже привязана к другому владельцу")

    cur.execute(
        "INSERT INTO chats (peer_id, owner_id, bot_enabled) VALUES (?,?,1) "
        "ON CONFLICT(peer_id) DO UPDATE SET owner_id=excluded.owner_id, bot_enabled=1",
        (peer_id, from_id),
    )
    set_chat_rank(peer_id, from_id, 100)
    conn.commit()
    send(
        vk, peer_id,
        f"✅ Беседа привязана.\n"
        f"👑 Владелец беседы: {user_name(vk, from_id)}\n"
        f"🆔 peer_id: {peer_id}",
    )
