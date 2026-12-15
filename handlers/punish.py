import time
from vk_api.exceptions import ApiError
from database import conn, cur
from ranks import rank_name
from utils import (
    send, try_delete, parse_args, parse_duration, format_duration,
    user_name, user_names, punishment_card, rate_ok,
)
from logger import log_punishment


def get_chat_rank(peer_id, user_id):
    cur.execute("SELECT rank FROM chat_members WHERE peer_id=? AND user_id=?", (peer_id, user_id))
    r = cur.fetchone()
    return r[0] if r else 0


def set_chat_rank(peer_id, user_id, rank):
    cur.execute(
        """INSERT INTO chat_members (peer_id, user_id, rank) VALUES (?,?,?)
           ON CONFLICT(peer_id, user_id) DO UPDATE SET rank=excluded.rank""",
        (peer_id, user_id, rank),
    )
    conn.commit()


def get_global_rank(user_id):
    cur.execute("SELECT global_rank FROM users WHERE user_id=?", (user_id,))
    r = cur.fetchone()
    return r[0] if r else 0


def effective_rank(peer_id, user_id):
    return max(get_chat_rank(peer_id, user_id), get_global_rank(user_id))


def can_act_on(actor, target, peer_id, min_rank):
    if rate_ok(actor) is False:
        return False, "⏳ Слишком много действий, подождите"
    a = effective_rank(peer_id, actor)
    t = effective_rank(peer_id, target)
    if a < min_rank:
        return False, f"⛔ Требуется звание {rank_name(min_rank)}+"
    if actor != target and a <= t:
        return False, "⛔ Нельзя наказать равного или высшего по званию"
    return True, None


def is_muted(peer_id, user_id):
    cur.execute(
        "SELECT muted_until FROM chat_members WHERE peer_id=? AND user_id=?",
        (peer_id, user_id),
    )
    r = cur.fetchone()
    return bool(r and r[0] > time.time())


def _resolve_target(vk, msg):
    p = parse_args(msg, with_target=True)
    if p["target"] == -1:
        return None, p["args"]
    return p["target"], p["args"]


def cmd_mute(vk, msg, peer_id, from_id):
    target, args = _resolve_target(vk, msg)
    if not target:
        return send(vk, peer_id, "❌ Укажите пользователя ответом или @упоминанием")
    ok, err = can_act_on(from_id, target, peer_id, min_rank=20)
    if not ok:
        return send(vk, peer_id, err)

    duration = parse_duration(args[0]) if args else 3600
    reason = " ".join(args[1:]) if len(args) > 1 else "не указана"

    until = int(time.time()) + duration
    cur.execute(
        """INSERT INTO chat_members (peer_id, user_id, muted_until) VALUES (?,?,?)
           ON CONFLICT(peer_id, user_id) DO UPDATE SET muted_until=excluded.muted_until""",
        (peer_id, target, until),
    )
    conn.commit()

    if "reply_message" in msg:
        try_delete(vk, msg["reply_message"]["id"])

    names = user_names(vk, [from_id, target])
    card = punishment_card(
        "МУТ", names[from_id], names[target],
        reason, format_duration(duration),
    )
    send(vk, peer_id, card)
    log_punishment(vk, f"МУТ peer={peer_id}\n{card}")


def cmd_unmute(vk, msg, peer_id, from_id):
    target, _ = _resolve_target(vk, msg)
    if not target:
        return send(vk, peer_id, "❌ Укажите пользователя")
    ok, err = can_act_on(from_id, target, peer_id, min_rank=20)
    if not ok:
        return send(vk, peer_id, err)
    cur.execute(
        "UPDATE chat_members SET muted_until=0 WHERE peer_id=? AND user_id=?",
        (peer_id, target),
    )
    conn.commit()
    send(vk, peer_id, f"✅ {user_name(vk, target)} размучен")


def cmd_warn(vk, msg, peer_id, from_id):
    target, args = _resolve_target(vk, msg)
    if not target:
        return send(vk, peer_id, "❌ Укажите пользователя")
    ok, err = can_act_on(from_id, target, peer_id, min_rank=20)
    if not ok:
        return send(vk, peer_id, err)

    reason = " ".join(args) if args else "не указана"
    cur.execute(
        "INSERT INTO warnings (peer_id, user_id, warned_by, reason, created_at) VALUES (?,?,?,?,?)",
        (peer_id, target, from_id, reason, int(time.time())),
    )
    conn.commit()

    cur.execute(
        "SELECT COUNT(*) FROM warnings WHERE peer_id=? AND user_id=?",
        (peer_id, target),
    )
    count = cur.fetchone()[0]
    names = user_names(vk, [from_id, target])

    if count >= 3:
        until = int(time.time()) + 3600
        cur.execute(
            """INSERT INTO chat_members (peer_id, user_id, muted_until) VALUES (?,?,?)
               ON CONFLICT(peer_id, user_id) DO UPDATE SET muted_until=excluded.muted_until""",
            (peer_id, target, until),
        )
        cur.execute(
            "DELETE FROM warnings WHERE peer_id=? AND user_id=?",
            (peer_id, target),
        )
        conn.commit()
        return send(
            vk, peer_id,
            punishment_card(
                "МУТ (3/3 варна)", names[from_id], names[target],
                reason, "1 час",
            ),
        )

    card = punishment_card("ПРЕДУПРЕЖДЕНИЕ", names[from_id], names[target], reason)
    send(vk, peer_id, f"{card}\n📊 Варнов: {count}/3")
    log_punishment(vk, f"WARN peer={peer_id}\n{card}")


def cmd_warns(vk, msg, peer_id, from_id):
    target, _ = _resolve_target(vk, msg)
    if not target:
        return send(vk, peer_id, "❌ Укажите пользователя")
    cur.execute(
        "SELECT reason, created_at FROM warnings WHERE peer_id=? AND user_id=? ORDER BY id",
        (peer_id, target),
    )
    rows = cur.fetchall()
    if not rows:
        return send(vk, peer_id, f"✅ У {user_name(vk, target)} нет предупреждений")
    lines = [f"📋 Варны {user_name(vk, target)}:"]
    for i, (r, t) in enumerate(rows, 1):
        lines.append(f"  {i}. {time.strftime('%d.%m %H:%M', time.localtime(t))} — {r}")
    send(vk, peer_id, "\n".join(lines))


def _kick(vk, peer_id, target):
    chat_id = peer_id - 2_000_000_000
    try:
        vk.messages.removeChatUser(chat_id=chat_id, user_id=target)
        return True
    except ApiError:
        return False


def cmd_kick(vk, msg, peer_id, from_id):
    target, args = _resolve_target(vk, msg)
    if not target:
        return send(vk, peer_id, "❌ Укажите пользователя")
    ok, err = can_act_on(from_id, target, peer_id, min_rank=30)
    if not ok:
        return send(vk, peer_id, err)
    reason = " ".join(args) if args else "не указана"
    names = user_names(vk, [from_id, target])
    if _kick(vk, peer_id, target):
        card = punishment_card("КИК", names[from_id], names[target], reason)
        send(vk, peer_id, card)
        log_punishment(vk, f"KICK peer={peer_id}\n{card}")
    else:
        send(vk, peer_id, "⚠️ Не удалось исключить (нужны права админа у бота)")


def cmd_ban(vk, msg, peer_id, from_id):
    target, args = _resolve_target(vk, msg)
    if not target:
        return send(vk, peer_id, "❌ Укажите пользователя")
    ok, err = can_act_on(from_id, target, peer_id, min_rank=30)
    if not ok:
        return send(vk, peer_id, err)
    reason = " ".join(args) if args else "не указана"
    cur.execute(
        "UPDATE chat_members SET rank=-1000 WHERE peer_id=? AND user_id=?",
        (peer_id, target),
    )
    conn.commit()
    _kick(vk, peer_id, target)
    names = user_names(vk, [from_id, target])
    card = punishment_card("БАН (в беседе)", names[from_id], names[target], reason)
    send(vk, peer_id, card)
    log_punishment(vk, f"BAN peer={peer_id}\n{card}")


def cmd_unban(vk, msg, peer_id, from_id):
    target, _ = _resolve_target(vk, msg)
    if not target:
        return send(vk, peer_id, "❌ Укажите пользователя")
    cur.execute(
        "UPDATE chat_members SET rank=0 WHERE peer_id=? AND user_id=? AND rank=-1000",
        (peer_id, target),
    )
    conn.commit()
    send(vk, peer_id, f"✅ {user_name(vk, target)} разбанен (может вернуться)")


_gban_cache = {}


def is_gbanned(user_id) -> bool:
    global _gban_cache
    if user_id in _gban_cache and _gban_cache[user_id] > time.time():
        return True
    cur.execute("SELECT 1 FROM global_bans WHERE user_id=?", (user_id,))
    hit = cur.fetchone() is not None
    _gban_cache[user_id] = time.time() + 60
    if len(_gban_cache) > 1000:
        now = time.time()
        _gban_cache = {k: v for k, v in _gban_cache.items() if v > now}
    return hit


def invalidate_gban(user_id):
    _gban_cache.pop(user_id, None)


def cmd_gban(vk, msg, peer_id, from_id):
    target, args = _resolve_target(vk, msg)
    if not target:
        return send(vk, peer_id, "❌ Укажите пользователя")
    actor_rank = effective_rank(peer_id, from_id)
    if actor_rank < 60:
        return send(vk, peer_id, "⛔ Требуется Ст. Админ+ (60)")
    target_rank = effective_rank(peer_id, target)
    if actor_rank <= target_rank:
        return send(vk, peer_id, "⛔ Нельзя забанить равного или высшего")

    reason = " ".join(args) if args else "не указана"
    cur.execute(
        """INSERT OR REPLACE INTO global_bans (user_id, banned_by, reason, banned_at)
           VALUES (?,?,?,?)""",
        (target, from_id, reason, int(time.time())),
    )
    conn.commit()
    invalidate_gban(target)

    cur.execute("SELECT peer_id FROM chats WHERE peer_id >= 2000000000")
    kicked = 0
    for (p,) in cur.fetchall():
        if _kick(vk, p, target):
            kicked += 1

    names = user_names(vk, [from_id, target])
    card = punishment_card(
        "ГЛОБАЛЬНЫЙ БАН", names[from_id], names[target],
        reason, f"кик из {kicked} бесед",
    )
    send(vk, peer_id, card)
    log_punishment(vk, f"GBAN target={target}\n{card}")
