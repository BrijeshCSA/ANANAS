from config import ADMIN_IDS
from database import conn, cur
from utils import send
from handlers.punish import get_global_rank, invalidate_gban


def is_admin(user_id) -> bool:
    return user_id in ADMIN_IDS or get_global_rank(user_id) >= 90


def cmd_admin(vk, msg, peer_id, from_id):
    if from_id != peer_id:
        return
    if not is_admin(from_id):
        return send(vk, peer_id, "⛔ Нет доступа")

    cur.execute("SELECT COUNT(*) FROM chats")
    chats = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM users")
    users = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM global_bans")
    gbans = cur.fetchone()[0]

    text = (
        "🛠️ **Админ-панель**\n\n"
        f"💬 Чатов: {chats}\n"
        f"👤 Пользователей: {users}\n"
        f"🚫 Глобальных банов: {gbans}\n\n"
        "Команды:\n"
        "  /admin_chats — список чатов\n"
        "  /admin_gbans — список гбанов\n"
        "  /admin_unban <id> — снять гбан\n"
        "  /admin_broadcast <текст> — рассылка по чатам"
    )
    send(vk, peer_id, text)


def cmd_admin_chats(vk, msg, peer_id, from_id):
    if from_id != peer_id or not is_admin(from_id):
        return
    cur.execute("SELECT peer_id, title, bot_enabled FROM chats WHERE peer_id >= 2000000000 ORDER BY peer_id LIMIT 30")
    rows = cur.fetchall()
    if not rows:
        return send(vk, peer_id, "Нет чатов")
    lines = ["💬 Чаты:"]
    for p, t, e in rows:
        lines.append(f"  {p} — {t or '—'} {'🟢' if e else '🔴'}")
    send(vk, peer_id, "\n".join(lines))


def cmd_admin_gbans(vk, msg, peer_id, from_id):
    if from_id != peer_id or not is_admin(from_id):
        return
    cur.execute("SELECT user_id, reason FROM global_bans ORDER BY banned_at DESC LIMIT 30")
    rows = cur.fetchall()
    if not rows:
        return send(vk, peer_id, "Гбанов нет")
    lines = ["🚫 Глобальные баны:"]
    for uid, r in rows:
        lines.append(f"  id{uid} — {r}")
    send(vk, peer_id, "\n".join(lines))


def cmd_admin_unban(vk, msg, peer_id, from_id):
    if from_id != peer_id or not is_admin(from_id):
        return
    parts = msg.get("text", "").split()
    if len(parts) < 2 or not parts[1].isdigit():
        return send(vk, peer_id, "Использование: /admin_unban <user_id>")
    uid = int(parts[1])
    cur.execute("DELETE FROM global_bans WHERE user_id=?", (uid,))
    conn.commit()
    invalidate_gban(uid)
    send(vk, peer_id, f"✅ Гбан снят с id{uid}")


def cmd_admin_broadcast(vk, msg, peer_id, from_id):
    if from_id != peer_id or not is_admin(from_id):
        return
    parts = msg.get("text", "").split(maxsplit=1)
    if len(parts) < 2:
        return send(vk, peer_id, "Использование: /admin_broadcast <текст>")
    text = parts[1]
    cur.execute("SELECT peer_id FROM chats WHERE bot_enabled=1 AND peer_id >= 2000000000")
    ok = 0
    for (p,) in cur.fetchall():
        try:
            vk.messages.send(peer_id=p, message=f"📢 {text}", random_id=0)
            ok += 1
        except Exception:
            pass
    send(vk, peer_id, f"✅ Отправлено в {ok} чатов")
