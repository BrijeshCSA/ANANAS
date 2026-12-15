import time
import random
from database import conn, cur
from catalogs import SHOP_ITEMS
from utils import send, parse_args, user_name, format_duration


def get_balance(user_id: int) -> int:
    cur.execute("SELECT balance FROM users WHERE user_id=?", (user_id,))
    r = cur.fetchone()
    return r[0] if r else 0


def add_balance(user_id: int, amount: int):
    cur.execute(
        "INSERT INTO users (user_id, balance) VALUES (?,?) "
        "ON CONFLICT(user_id) DO UPDATE SET balance = balance + ?",
        (user_id, amount, amount),
    )
    conn.commit()


def can_use_cd(user_id: int, key: str, seconds: int) -> int:
    cur.execute("SELECT last_used FROM cooldowns WHERE user_id=? AND cmd=?", (user_id, key))
    r = cur.fetchone()
    if r and time.time() - r[0] < seconds:
        return int(seconds - (time.time() - r[0]))
    return 0


def set_cd(user_id: int, key: str):
    cur.execute(
        "INSERT INTO cooldowns (user_id, cmd, last_used) VALUES (?,?,?) "
        "ON CONFLICT(user_id, cmd) DO UPDATE SET last_used=excluded.last_used",
        (user_id, key, int(time.time())),
    )
    conn.commit()


def get_installed_bonus(user_id: int, category: str) -> int:
    cur.execute(
        "SELECT item_key FROM inventory WHERE user_id=? AND installed=1",
        (user_id,),
    )
    best = 0
    for (key,) in cur.fetchall():
        it = SHOP_ITEMS.get(key)
        if it and it.get("category") == category:
            best = max(best, it.get("bonus", 0))
    return best


def cmd_balance(vk, msg, peer_id, from_id):
    send(vk, peer_id, f"💰 Баланс {user_name(vk, from_id)}: {get_balance(from_id)}")


def cmd_daily(vk, msg, peer_id, from_id):
    left = can_use_cd(from_id, "daily", 86400)
    if left:
        return send(vk, peer_id, f"⏳ Следующий бонус через {format_duration(left)}")
    bonus = 500 + get_installed_bonus(from_id, "phone")
    set_cd(from_id, "daily")
    add_balance(from_id, bonus)
    extra = "" if bonus == 500 else f" (телефон: +{bonus - 500})"
    send(vk, peer_id, f"🎁 Ежедневный бонус: +{bonus} 💰{extra}")

    from handlers.tasks import track_event
    track_event(from_id, "daily", 1)


def cmd_work(vk, msg, peer_id, from_id):
    left = can_use_cd(from_id, "work", 3600)
    if left:
        return send(vk, peer_id, f"⏳ Отдыхайте ещё {format_duration(left)}")
    amount = random.randint(200, 500)
    set_cd(from_id, "work")
    add_balance(from_id, amount)
    send(vk, peer_id, f"💼 Вы заработали {amount} 💰")

    from handlers.tasks import track_event
    track_event(from_id, "work", 1)


def cmd_transfer(vk, msg, peer_id, from_id):
    p = parse_args(msg, with_target=True)
    if not p["target"] or not p["args"]:
        return send(vk, peer_id, "Использование: /перевод @user <сумма>")
    try:
        amount = int(p["args"][0])
    except ValueError:
        return send(vk, peer_id, "❌ Сумма должна быть числом")
    if amount <= 0:
        return send(vk, peer_id, "❌ Сумма должна быть > 0")
    if get_balance(from_id) < amount:
        return send(vk, peer_id, "❌ Недостаточно средств")
    add_balance(from_id, -amount)
    add_balance(p["target"], amount)
    send(vk, peer_id, f"✅ Переведено {amount} 💰 → {user_name(vk, p['target'])}")

    from handlers.tasks import track_event
    track_event(from_id, "transfer", amount)
