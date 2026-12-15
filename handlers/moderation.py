from database import conn, cur
from utils import send, try_delete, parse_args, rate_ok
from handlers.punish import can_act_on, effective_rank


def cmd_clear(vk, msg, peer_id, from_id):
    if "reply_message" not in msg:
        return send(vk, peer_id, "❌ Ответьте на сообщение, которое нужно удалить")
    target = msg["reply_message"].get("from_id")
    ok, err = can_act_on(from_id, target, peer_id, min_rank=20)
    if not ok:
        return send(vk, peer_id, err)
    try_delete(vk, msg["reply_message"]["id"])


def cmd_zov(vk, msg, peer_id, from_id):
    if rate_ok(from_id, limit=1, window=30) is False:
        return send(vk, peer_id, "⏳ /zov можно раз в 30 сек")
    if effective_rank(peer_id, from_id) < 30:
        return send(vk, peer_id, "⛔ Требуется Модератор+ (30)")
    try:
        members = vk.messages.getConversationMembers(peer_id=peer_id, count=200)
    except Exception:
        return send(vk, peer_id, "⚠️ Не удалось получить участников")
    mentions = [f"[id{m['member_id']}|@]" for m in members["items"] if m["member_id"] > 0]
    if not mentions:
        return
    for i in range(0, len(mentions), 50):
        chunk = ", ".join(mentions[i:i+50])
        send(vk, peer_id, f"📣 Созыв! {chunk}")


def cmd_off(vk, msg, peer_id, from_id):
    if effective_rank(peer_id, from_id) < 50:
        return send(vk, peer_id, "⛔ Требуется Админ+ (50)")
    cur.execute("UPDATE chats SET bot_enabled=0 WHERE peer_id=?", (peer_id,))
    conn.commit()
    send(vk, peer_id, "🛑 Бот выключен в этой беседе")


def cmd_start(vk, msg, peer_id, from_id):
    cur.execute("UPDATE chats SET bot_enabled=1 WHERE peer_id=?", (peer_id,))
    conn.commit()
    send(vk, peer_id, "✅ Бот включён в этой беседе")


def cmd_rules(vk, msg, peer_id, from_id):
    cur.execute("SELECT rules FROM chats WHERE peer_id=?", (peer_id,))
    row = cur.fetchone()
    if not row or not row[0]:
        return send(vk, peer_id, "📜 Правила не заданы. Используйте /setrules <текст>")
    send(vk, peer_id, f"📜 Правила беседы:\n\n{row[0]}")


def cmd_setrules(vk, msg, peer_id, from_id):
    if effective_rank(peer_id, from_id) < 50:
        return send(vk, peer_id, "⛔ Требуется Админ+ (50)")
    p = parse_args(msg, with_target=False)
    text = " ".join(p["args"])
    if not text:
        return send(vk, peer_id, "Использование: /setrules <текст>")
    cur.execute(
        "INSERT INTO chats (peer_id, rules) VALUES (?,?) "
        "ON CONFLICT(peer_id) DO UPDATE SET rules=excluded.rules",
        (peer_id, text),
    )
    conn.commit()
    send(vk, peer_id, "✅ Правила обновлены")
