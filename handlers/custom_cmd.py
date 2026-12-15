from database import conn, cur
from utils import send, parse_args


def try_handle(vk, msg, peer_id, from_id) -> bool:
    text = msg.get("text", "").strip()
    if not text.startswith("/"):
        return False
    low = text.lower()

    if low.startswith("/cmd создать"):
        p = parse_args(msg, with_target=False)
        if len(p["args"]) < 3:
            send(vk, peer_id, "Использование: /cmd создать <триггер> <ответ>")
            return True
        trigger = p["args"][1].lower()
        response = " ".join(p["args"][2:])
        cur.execute(
            "INSERT OR REPLACE INTO custom_commands (owner_id, trigger, response) VALUES (?,?,?)",
            (from_id, trigger, response),
        )
        conn.commit()
        send(vk, peer_id, f"✅ Команда {trigger} добавлена (только для вас)")
        return True

    cur.execute(
        "SELECT response FROM custom_commands WHERE owner_id=? AND trigger=?",
        (from_id, low),
    )
    row = cur.fetchone()
    if row:
        send(vk, peer_id, row[0])
        return True

    return False
