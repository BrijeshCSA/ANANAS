from database import conn, cur
from utils import send, user_name
from handlers.punish import effective_rank

# Гарантированно создаём таблицы пулов в текущей базе
conn.executescript("""
CREATE TABLE IF NOT EXISTS pools (
    pool_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    creator_id INTEGER
);

CREATE TABLE IF NOT EXISTS pool_chats (
    pool_id INTEGER,
    peer_id INTEGER,
    PRIMARY KEY (pool_id, peer_id)
);
""")
conn.commit()


def _get_pool(name_or_id):
    if str(name_or_id).isdigit():
        cur.execute("SELECT pool_id, name, creator_id FROM pools WHERE pool_id=?", (int(name_or_id),))
    else:
        cur.execute("SELECT pool_id, name, creator_id FROM pools WHERE lower(name)=lower(?)", (name_or_id,))
    return cur.fetchone()


def cmd_pool(vk, msg, peer_id, from_id):
    parts = msg.get("text", "").strip().split(maxsplit=2)
    sub = parts[1].lower() if len(parts) > 1 else ""

    try:
        if sub == "создать":
            if len(parts) < 3 or not parts[2].strip():
                return send(vk, peer_id, "Использование: /пул создать <название>")
            name = parts[2].strip()
            cur.execute("INSERT INTO pools (name, creator_id) VALUES (?,?)", (name, from_id))
            pid = cur.lastrowid
            conn.commit()
            send(vk, peer_id, f"✅ Пул «{name}» создан (id={pid}). Добавь чаты: /пул добавить {name}")

        elif sub == "добавить":
            if peer_id < 2_000_000_000:
                return send(vk, peer_id, "❌ Команду нужно писать внутри беседы, которую привязываешь")
            if len(parts) < 3:
                return send(vk, peer_id, "Использование: /пул добавить <название|id>")
            p = _get_pool(parts[2])
            if not p:
                return send(vk, peer_id, "❌ Пул не найден")
            pid, name, creator = p
            if creator != from_id and effective_rank(peer_id, from_id) < 90:
                return send(vk, peer_id, "⛔ Только создатель пула может добавлять чаты")
            cur.execute("INSERT OR IGNORE INTO pool_chats (pool_id, peer_id) VALUES (?,?)", (pid, peer_id))
            conn.commit()
            send(vk, peer_id, f"✅ Этот чат привязан к пулу «{name}»")

        elif sub == "отвязать":
            if len(parts) < 3:
                return send(vk, peer_id, "Использование: /пул отвязать <название|id>")
            p = _get_pool(parts[2])
            if not p:
                return send(vk, peer_id, "❌ Пул не найден")
            pid, name, creator = p
            if creator != from_id and effective_rank(peer_id, from_id) < 90:
                return send(vk, peer_id, "⛔ Нет прав")
            cur.execute("DELETE FROM pool_chats WHERE pool_id=? AND peer_id=?", (pid, peer_id))
            conn.commit()
            send(vk, peer_id, f"✅ Чат отвязан от пула «{name}»")

        elif sub == "список":
            if len(parts) < 3:
                cur.execute("SELECT pool_id, name FROM pools ORDER BY pool_id LIMIT 30")
                rows = cur.fetchall()
                if not rows:
                    return send(vk, peer_id, "Пулов нет")
                lines = ["📋 Пулы:"]
                for pid, name in rows:
                    cur.execute("SELECT COUNT(*) FROM pool_chats WHERE pool_id=?", (pid,))
                    cnt = cur.fetchone()[0]
                    lines.append(f"  #{pid} {name} — чатов: {cnt}")
                return send(vk, peer_id, "\n".join(lines))
            p = _get_pool(parts[2])
            if not p:
                return send(vk, peer_id, "❌ Пул не найден")
            pid, name, _ = p
            cur.execute("SELECT peer_id FROM pool_chats WHERE pool_id=?", (pid,))
            chats = [str(r[0]) for r in cur.fetchall()]
            send(vk, peer_id, f"Пул «{name}» (#{pid}):\n  " + (", ".join(chats) if chats else "пусто"))

        elif sub == "трансляция":
            rest = msg.get("text", "").split(maxsplit=3)
            if len(rest) < 4:
                return send(vk, peer_id, "Использование: /пул трансляция <название|id> <текст>")
            p = _get_pool(rest[2])
            if not p:
                return send(vk, peer_id, "❌ Пул не найден")
            pid, name, creator = p
            if creator != from_id and effective_rank(peer_id, from_id) < 90:
                return send(vk, peer_id, "⛔ Нет прав")
            text = rest[3]
            cur.execute("SELECT peer_id FROM pool_chats WHERE pool_id=?", (pid,))
            sent = 0
            for (target_peer,) in cur.fetchall():
                if target_peer == peer_id:
                    continue
                send(vk, target_peer, f"📢 [{name}] {user_name(vk, from_id)}: {text}")
                sent += 1
            send(vk, peer_id, f"📡 Отправлено в {sent} чат(ов) пула «{name}»")

        else:
            send(
                vk, peer_id,
                "📦 **Пулы чатов**\n"
                "/пул создать <название>\n"
                "/пул добавить <название> (в беседе)\n"
                "/пул отвязать <название>\n"
                "/пул список [название]\n"
                "/пул трансляция <название> <текст>"
            )
    except Exception as e:
        send(vk, peer_id, f"❌ Ошибка пула: {e}")
