import re
import time
import logging
from collections import defaultdict
import vk_api

_buckets = defaultdict(list)


def rate_ok(user_id: int, limit: int = 3, window: int = 10) -> bool:
    now = time.time()
    _buckets[user_id] = [t for t in _buckets[user_id] if now - t < window]
    if len(_buckets[user_id]) >= limit:
        return False
    _buckets[user_id].append(now)
    return True


def send(vk, peer_id, message, **kw):
    try:
        vk.messages.send(peer_id=peer_id, message=message, random_id=0, **kw)
    except vk_api.VkApiError as e:
        logging.warning("send fail peer=%s: %s", peer_id, e)


def try_delete(vk, message_id):
    try:
        vk.messages.delete(message_ids=message_id, delete_for_all=1)
    except vk_api.VkApiError:
        pass


def parse_args(msg, with_target=True):
    text = msg.get("text", "").strip()
    parts = text.split(maxsplit=1)
    rest = parts[1] if len(parts) > 1 else ""

    target = None
    if with_target:
        if "reply_message" in msg:
            target = msg["reply_message"].get("from_id")
        else:
            m = re.search(r"\[(?:id|club)(\d+)\|[^\]]+\]", rest)
            if m:
                target = int(m.group(1))
                rest = re.sub(r"\[(?:id|club)\d+\|[^\]]+\]\s*", "", rest).strip()
            elif rest.startswith("@"):
                target = -1
                m2 = re.match(r"@(\S+)\s*", rest)
                if m2:
                    rest = rest[m2.end():].strip()
    return {"target": target, "args": rest.split()}


def parse_duration(s: str) -> int:
    s = s.lower().strip()
    mult = {"с": 1, "м": 60, "ч": 3600, "д": 86400}
    for k, v in mult.items():
        if s.endswith(k):
            try:
                return max(1, int(s[:-1]) * v)
            except ValueError:
                pass
    return 3600


def format_duration(sec: int) -> str:
    if sec >= 86400:
        return f"{sec // 86400} дн."
    if sec >= 3600:
        return f"{sec // 3600} ч."
    if sec >= 60:
        return f"{sec // 60} мин."
    return f"{sec} сек."


_names_cache = {}


def user_name(vk, uid: int) -> str:
    if uid in _names_cache:
        return _names_cache[uid]
    try:
        u = vk.users.get(user_ids=uid, fields="first_name,last_name")[0]
        n = f"{u['first_name']} {u['last_name']}".strip()
    except Exception:
        n = f"id{uid}"
    _names_cache[uid] = n
    return n


def punishment_card(action, actor, target, reason="", duration=""):
    lines = [
        f"╔═══ ⚖️  {action} ═══╗",
        f"║ 👤 Нарушитель: {target}",
        f"║ 🛡️ Выдал: {actor}",
    ]
    if reason:
        lines.append(f"║ 📝 Причина: {reason}")
    if duration:
        lines.append(f"║ ⏱️ Срок: {duration}")
    lines.append("╚══════════════════════╝")
    return "\n".join(lines)
