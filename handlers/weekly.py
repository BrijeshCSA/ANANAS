import random
import time
from database import conn, cur
from utils import send
from handlers.economy import add_balance

WEEKLY_POOL = [
    ("work",        25,     5_000,  "Поработать 25 раз"),
    ("casino",      15,     8_000,  "Сыграть в казино 15 раз"),
    ("message",     200,    6_000,  "Отправить 200 сообщений"),
    ("biz_collect", 5,      10_000, "Собрать доход с бизнеса 5 раз"),
    ("daily",       7,      4_000,  "Забрать /daily 7 раз"),
    ("prize",       7,      4_000,  "Забрать /приз 7 раз"),
    ("buy",         5,      7_000,  "Купить 5 предметов в магазине"),
    ("transfer",    50_000, 10_000, "Перевести 50 000💰 другим"),
    ("casino_win",  10_000, 15_000, "Выиграть 10 000💰 в казино"),
]

WEEKLY_DESC = {(ev, tgt): desc for ev, tgt, _, desc in WEEKLY_POOL}


def _week() -> int:
    return int(time.time() // (86400 * 7))


def ensure_weekly(user_id: int):
    week = _week()
    cur.execute("SELECT COUNT(*) FROM weekly_tasks WHERE user_id=? AND week=?", (user_id, week))
    if cur.fetchone()[0] > 0:
        return
    picked = random.sample(WEEKLY_POOL, 3)
    for ev, tgt, rew, _ in picked:
        cur.execute(
            "INSERT OR IGNORE INTO weekly_tasks "
            "(user_id, task_key, progress, target, reward, completed, claimed, week) "
            "VALUES (?,?,0,?,?,0,0,?)",
            (user_id, ev, tgt, rew, week),
        )
    conn.commit()


def track_weekly(user_id: int, event: str, amount: int = 1):
    week = _week()
    cur.execute(
        "SELECT id, progress, target, completed FROM weekly_tasks "
        "WHERE user_id=? AND week=? AND task_key=?",
        (user_id, week, event),
    )
    row = cur.fetchone()
    if not row or row[3]:
        return
    tid, progress, target, _ = row
    new = progress + amount
    if new >= target:
        cur.execute("UPDATE weekly_tasks SET progress=?, completed=1 WHERE id=?", (target, tid))
    else:
        cur.execute("UPDATE weekly_tasks SET progress=? WHERE id=?", (new, tid))
    conn.commit()


def cmd_weeklies(vk, msg, peer_id, from_id):
    ensure_weekly(from_id)
    week = _week()
    cur.execute(
        "SELECT task_key, progress, target, reward, completed, claimed "
        "FROM weekly_tasks WHERE user_id=? AND week=? ORDER BY id",
        (from_id, week),
    )
    rows = cur.fetchall()
    lines = ["📅 Недельные задания (сброс каждый понедельник):", ""]
    done = 0
    for ev, prog, tgt, rew, comp, claimed in rows:
        desc = WEEKLY_DESC.get((ev, tgt), f"{ev} {tgt}")
        if claimed:
            status = "💰 получено"
        elif comp:
            status = "✅ готово"
            done += 1
        else:
            status = f"{prog}/{tgt}"
        lines.append(f"  • {desc} — {rew}💰  [{status}]")
    if done:
        lines.append(f"\n👉 /недзадание — получить {done} наград")
    send(vk, peer_id, "\n".join(lines))


def cmd_claim_weekly(vk, msg, peer_id, from_id):
    ensure_weekly(from_id)
    week = _week()
    cur.execute(
        "SELECT id, reward FROM weekly_tasks "
        "WHERE user_id=? AND week=? AND completed=1 AND claimed=0",
        (from_id, week),
    )
    rows = cur.fetchall()
    if not rows:
        return send(vk, peer_id, "❌ Нет готовых недельных заданий")
    total = sum(rew for _, rew in rows)
    for tid, _ in rows:
        cur.execute("UPDATE weekly_tasks SET claimed=1 WHERE id=?", (tid,))
    add_balance(from_id, total)
    send(vk, peer_id, f"✅ Получено {total}💰 за {len(rows)} недельн. заданий")
