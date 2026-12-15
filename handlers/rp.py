import re
from database import conn, cur
from utils import send, parse_args, user_name
from handlers.punish import effective_rank

RP_ACTIONS = {
    "обнять":     ("нежно обнял(а)", "🤗"),
    "поцеловать": ("поцеловал(а)", "😘"),
    "ударить":    ("ударил(а)", "👊"),
    "погладить":  ("погладил(а)", "✋"),
    "кинуть":     ("кинул(а) в", "🧱"),
    "пнуть":      ("пнул(а)", "🦵"),
    "укусить":    ("укусил(а)", "😈"),
}


def _do_rp(vk, peer_id, from_id, target, action, emoji, verb):
    send(vk, peer_id, f"{emoji} {user_name(vk, from_id)} {verb} {user_name(vk, target)}")


def try_handle(vk, msg, peer_id, from_id) -> bool:
    text = msg.get("text", "").strip().lower()
    if not text.startswith("рп ") and not text.startswith("!рп"):
        return False

    p = parse_args(msg, with_target=False)
    args = p["args"]
    if not args:
        return False
    action = args[0]

    if action == "создать":
        _create_rp(vk, msg, peer_id, from_id, args[1:])
        return True

    if action in RP_ACTIONS:
        target = None
        if "reply_message" in msg:
            target = msg["reply_message"].get("from_id")
        elif len(args) > 1:
            m = re.search(r"\[id(\d+)\|", msg["text"])
            if m:
                target = int(m.group(1))
        if not target:
            send(vk, peer_id, "❌ Укажите пользователя ответом или @упоминанием")
            return True
        verb, emoji = RP_ACTIONS[action]
        _do_rp(vk, peer_id, from_id, target, action, emoji, verb)
        return True

    cur.execute(
        "SELECT response FROM custom_commands WHERE owner_id=? AND trigger=?",
        (0, f"рп {action}"),
    )
    row = cur.fetchone()
    if row and "reply_message" in msg:
        target = msg["reply_message"].get("from_id")
        send(vk, peer_id, row[0].replace("{target}", user_name(vk, target)))
    return True


def _create_rp(vk, msg, peer_id, from_id, args):
    if effective_rank(peer_id, from_id) < 30:
        return send(vk, peer_id, "⛔ Требуется Модератор+ (30)")
    if len(args) < 2:
        return send(vk, peer_id, "Использование: /рп создать <название> <текст с {target}>")
    trigger = f"рп {args[0].lower()}"
    response = " ".join(args[1:])
    cur.execute(
        "INSERT OR REPLACE INTO custom_commands (owner_id, trigger, response) VALUES (?,?,?)",
        (0, trigger, response),
    )
    conn.commit()
    send(vk, peer_id, f"✅ RP-команда «{args[0]}» создана. Используйте: рп {args[0]} (ответом на сообщение)")
