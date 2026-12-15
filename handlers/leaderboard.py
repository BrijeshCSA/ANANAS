import time
from database import cur
from utils import send, user_name


def cmd_top_balance(vk, msg, peer_id, from_id):
    cur.execute("SELECT user_id, balance FROM users ORDER BY balance DESC LIMIT 10")
    rows = cur.fetchall()
    if not rows:
        return send(vk, peer_id, "Топ пуст")
    lines = ["💎 Топ по балансу:"]
    medals = ["🥇", "🥈", "🥉"]
    for i, (uid, bal) in enumerate(rows):
        p = medals[i] if i < 3 else f"  {i + 1}."
        lines.append(f"  {p} {user_name(vk, uid)} — {bal}💰")
    send(vk, peer_id, "\n".join(lines))


def cmd_top_quests(vk, msg, peer_id, from_id):
    cur.execute(
        "SELECT user_id, total_claimed FROM quest_chains "
        "WHERE total_claimed > 0 ORDER BY total_claimed DESC LIMIT 10"
    )
    rows = cur.fetchall()
    if not rows:
        return send(vk, peer_id, "🏅 Пока никто не прошёл ни одного квеста")
    lines = ["🏅 Топ по квестам (за всё время):"]
    medals = ["🥇", "🥈", "🥉"]
    for i, (uid, cnt) in enumerate(rows):
        p = medals[i] if i < 3 else f"  {i + 1}."
        lines.append(f"  {p} {user_name(vk, uid)} — {cnt} дн.")
    send(vk, peer_id, "\n".join(lines))


def cmd_top_weekly(vk, msg, peer_id, from_id):
    week = int(time.time() // (86400 * 7))
    cur.execute(
        "SELECT user_id, SUM(target) FROM weekly_tasks "
        "WHERE week=? AND completed=1 GROUP BY user_id ORDER BY SUM(target) DESC LIMIT 10",
        (week,),
    )
    rows = cur.fetchall()
    if not rows:
        return send(vk, peer_id, "📅 На этой неделе ещё никто не выполнил недельных заданий")
    lines = ["📅 Топ недели (выполнено заданий):"]
    medals = ["🥇", "🥈", "🥉"]
    for i, (uid, cnt) in enumerate(rows):
        p = medals[i] if i < 3 else f"  {i + 1}."
        lines.append(f"  {p} {user_name(vk, uid)} — {cnt} ед.")
    send(vk, peer_id, "\n".join(lines))


def cmd_top_casino(vk, msg, peer_id, from_id):
    week = int(time.time() // (86400 * 7))
    cur.execute(
        "SELECT user_id, progress FROM weekly_tasks "
        "WHERE week=? AND task_key='casino_win' AND progress > 0 "
        "ORDER BY progress DESC LIMIT 10",
        (week,),
    )
    rows = cur.fetchall()
    if not rows:
        return send(vk, peer_id, "🎰 За эту неделю выигрышей ещё не было")
    lines = ["🎰 Топ выигрышей недели:"]
    medals = ["🥇", "🥈", "🥉"]
    for i, (uid, amt) in enumerate(rows):
        p = medals[i] if i < 3 else f"  {i + 1}."
        lines.append(f"  {p} {user_name(vk, uid)} — {amt}💰")
    send(vk, peer_id, "\n".join(lines))
