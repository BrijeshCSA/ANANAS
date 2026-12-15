import time
from database import conn, cur
from utils import send, parse_args, user_name
from handlers.punish import effective_rank

MAX_BONUS = 100_000
MAX_USES = 1000


def cmd_createpromo(vk, msg, peer_id, from_id):
    if effective_rank(peer_id, from_id) < 80:
        return send(vk, peer_id, "⛔ Требуется Ст. Куратор+ (80)")
    p = parse_args(msg, with_target=False)
    if len(p["args"]) < 3:
        return send(vk, peer_id, "Использование: /createpromo <код> <использований> <бонус>")
    code = p["args"][0].upper()
    if not (3 <= len(code) <= 20) or not code.isalnum():
        return send(vk, peer_id, "❌ Код: 3–20 символов, только буквы/цифры")
    try:
        uses, bonus = int(p["args"][1]), int(p["args"][2])
    except ValueError:
        return send(vk, peer_id, "❌ Использований и бонус должны быть числами")
    if not (1 <= uses <= MAX_USES):
        return send(vk, peer_id, f"❌ uses: 1–{MAX_USES}")
    if not (1 <= bonus <= MAX_BONUS):
        return send(vk, peer_id, f"❌ bonus: 1–{MAX_BONUS}")

    cur.execute("SELECT 1 FROM promos WHERE code=?", (code,))
    if cur.fetchone():
        return send(vk, peer_id, "❌ Промокод с таким кодом уже существует")

    cur.execute(
        "INSERT INTO promos (code, created_by, uses_left, bonus, created_at) VALUES (?,?,?,?,?)",
        (code, from_id, uses, bonus, int(time.time())),
    )
    conn.commit()
    send(vk, peer_id, f"🎁 Промокод создан\n🔑 {code}\n🔁 {uses} шт.\n💰 +{bonus}\n🛡️ {user_name(vk, from_id)}")


def cmd_promo(vk, msg, peer_id, from_id):
    p = parse_args(msg, with_target=False)
    if not p["args"]:
        return send(vk, peer_id, "Использование: /promo <код>")
    code = p["args"][0].upper()

    cur.execute("SELECT uses_left, bonus FROM promos WHERE code=?", (code,))
    row = cur.fetchone()
    if not row or row[0] <= 0:
        return send(vk, peer_id, "❌ Промокод недействителен")
    cur.execute("SELECT 1 FROM promo_uses WHERE code=? AND user_id=?", (code, from_id))
    if cur.fetchone():
        return send(vk, peer_id, "❌ Вы уже использовали этот промокод")

    cur.execute(
        "INSERT INTO users (user_id, balance) VALUES (?,?) "
        "ON CONFLICT(user_id) DO UPDATE SET balance=balance+?",
        (from_id, row[1], row[1]),
    )
    cur.execute("UPDATE promos SET uses_left=uses_left-1 WHERE code=?", (code,))
    cur.execute("INSERT INTO promo_uses (code, user_id, used_at) VALUES (?,?,?)",
                (code, from_id, int(time.time())))
    conn.commit()
    send(vk, peer_id, f"✅ Промокод активирован! +{row[1]} 💰")
