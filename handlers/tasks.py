import random
import time
from database import conn, cur
from config import GROUP_ID
from utils import send, format_duration
from handlers.economy import add_balance, can_use_cd, set_cd

TASK_POOL = [
    ("work",        3,    500,  "Поработать 3 раза"),
    ("work",        5,    1000, "Поработать 5 раз"),
    ("casino",      3,    700,  "Сыграть в казино 3 раза"),
    ("casino",      5,    1500, "Сыграть в казино 5 раз"),
    ("daily",       1,    300,  "Забрать /daily"),
    ("message",     20,   400,  "Отправить 20 сообщений"),
    ("biz_collect", 1,    600,  "Собрать доход с бизнеса"),
    ("transfer",    1000, 500,  "Перевести 1000💰 другому игроку"),
    ("buy",         1,    500,  "Купить что-то в магазине"),
    ("prize",       1,    300,  "Забрать /приз"),
]

DESC_MAP = {(ev, tgt): desc for ev, tgt, _, desc in TASK_POOL}


def _today() -> int:
    return int(time.time() // 86400)


def ensure_tasks(user_id: int):
    day = _today()
    cur.execute("SELECT COUNT(*) FROM daily_tasks WHERE user_id=? AND day=?", (user_id, day))
    if cur.fetchone()[0] > 0:
        return
    picked = random.sample(TASK_POOL, 3)
    for ev, tgt, rew, _ in picked:
        cur.execute(
            "INSERT OR IGNORE INTO daily_tasks "
            "(user_id, task_key, progress, target, reward, completed, claimed, day) "
            "VALUES (?,?,0,?,?,0,0,?)",
            (user_id, ev, tgt, rew, day),
        )
    conn.commit()


def track_event(user_id: int, event: str, amount: int = 1):
    day = _today()
    cur.execute(
        "SELECT id, progress, target, completed FROM daily_tasks "
        "WHERE user_id=? AND day=? AND task_key=?",
        (user_id, day, event),
    )
    row = cur.fetchone()
    if row and not row[3]:
        tid, progress, target, _ = row
        new = progress + amount
        if new >= target:
            cur.execute("UPDATE daily_tasks SET progress=?, completed=1 WHERE id=?", (target, tid))
        else:
            cur.execute("UPDATE daily_tasks SET progress=? WHERE id=?", (new, tid))
        conn.commit()

    from handlers.weekly import track_weekly
    track_weekly(user_id, event, amount)


def cmd_tasks(vk, msg, peer_id, from_id):
    ensure_tasks(from_id)
    day = _today()
    cur.execute(
        "SELECT task_key, progress, target, reward, completed, claimed "
        "FROM daily_tasks WHERE user_id=? AND day=? ORDER BY id",
        (from_id, day),
    )
    rows = cur.fetchall()
    lines = ["📋 Ежедневные задания (сброс в 00:00):", ""]
    done_unclaimed = 0
    for ev, prog, tgt, rew, comp, claimed in rows:
        desc = DESC_MAP.get((ev, tgt), f"{ev} {tgt}")
        if claimed:
            status = "💰 получено"
        elif comp:
            status = "✅ готово"
            done_unclaimed += 1
        else:
            status = f"{prog}/{tgt}"
        lines.append(f"  • {desc} — {rew}💰  [{status}]")
    if done_unclaimed:
        lines.append(f"\n👉 /задание забрать — получить награды ({done_unclaimed} шт.)")
    send(vk, peer_id, "\n".join(lines))


def cmd_claim_tasks(vk, msg, peer_id, from_id):
    ensure_tasks(from_id)
    day = _today()
    cur.execute(
        "SELECT id, reward FROM daily_tasks "
        "WHERE user_id=? AND day=? AND completed=1 AND claimed=0",
        (from_id, day),
    )
    rows = cur.fetchall()
    if not rows:
        return send(vk, peer_id, "❌ Нет готовых заданий для получения награды")
    total = sum(rew for _, rew in rows)
    for tid, _ in rows:
        cur.execute("UPDATE daily_tasks SET claimed=1 WHERE id=?", (tid,))
    add_balance(from_id, total)
    send(vk, peer_id, f"✅ Награды получены: +{total}💰 ({len(rows)} задан.)")


def cmd_prize(vk, msg, peer_id, from_id):
    left = can_use_cd(from_id, "prize", 86400)
    if left:
        return send(vk, peer_id, f"⏳ Следующий приз через {format_duration(left)}")
    set_cd(from_id, "prize")

    r = random.random()
    if r < 0.50:
        amount = 100
    elif r < 0.80:
        amount = 500
    elif r < 0.95:
        amount = 1_500
    elif r < 0.99:
        amount = 5_000
    elif r < 0.999:
        amount = 20_000
    else:
        amount = 100_000

    add_balance(from_id, amount)
    track_event(from_id, "prize", 1)

    if amount >= 20_000:
        send(vk, peer_id, f"🎉🎉 РЕДКИЙ ПРИЗ! {amount}💰 🎉🎉")
    elif amount >= 5_000:
        send(vk, peer_id, f"🎁 Хороший приз: {amount}💰")
    else:
        send(vk, peer_id, f"🎁 Приз: {amount}💰")


def cmd_sub_bonus(vk, msg, peer_id, from_id):
    cur.execute("SELECT 1 FROM sub_bonus WHERE user_id=?", (from_id,))
    if cur.fetchone():
        return send(vk, peer_id, "❌ Вы уже получали бонус за подписку")

    try:
        member = vk.groups.isMember(group_id=GROUP_ID, user_id=from_id)
        is_member = bool(member)
    except Exception as e:
        return send(vk, peer_id, f"⚠️ Не удалось проверить подписку: {e}")

    if not is_member:
        return send(
            vk, peer_id,
            f"❌ Вы не подписаны на сообщество.\n"
            f"Подпишитесь: https://vk.com/club{GROUP_ID}\n"
            f"Затем повторите /бонус"
        )

    reward = 5_000
    cur.execute(
        "INSERT INTO sub_bonus (user_id, claimed_at) VALUES (?,?)",
        (from_id, int(time.time())),
    )
    add_balance(from_id, reward)
    conn.commit()
    send(vk, peer_id, f"✅ Спасибо за подписку! Награда: +{reward}💰")
