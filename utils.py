import re
import time
import random
import socket
import logging
from collections import defaultdict
import vk_api

# Защита от зависания сетевых запросов
socket.setdefaulttimeout(15)

_buckets = defaultdict(list)


def rate_ok(user_id: int, limit: int = 3, window: int = 10) -> bool:
    return True


def send(vk, peer_id, message, **kw):
    for attempt in range(3):
        try:
            kw["random_id"] = random.randint(1, 2_147_483_647)
            vk.messages.send(peer_id=peer_id, message=message, **kw)
            return True
        except vk_api.VkApiError as e:
            logging.warning("send fail peer=%s attempt=%s code=%s: %s", peer_id, attempt, getattr(e, "code", "?"), e)
            if getattr(e, "code", None) in (6, 9):
                time.sleep(1)
                continue
            return False
        except Exception as e:
            logging.warning("send error peer=%s: %s", peer_id, e)
            return False
    return False


def try_delete(vk, message_id):
    try:
        vk.messages.delete(message_ids=message_id, delete_for_all=1)
    except Exception:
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
    return user_names(vk, [uid]).get(uid, f"id{uid}")


def user_names(vk, uids) -> dict:
    clean = []
    for u in uids:
        try:
            iu = int(u)
        except (TypeError, ValueError):
            continue
        if iu > 0:
            clean.append(iu)

    uncached = [u for u in clean if u not in _names_cache]
    if uncached:
        try:
            users = vk.users.get(
                user_ids=",".join(map(str, uncached)),
                fields="first_name,last_name",
            )
            for u in users:
                _names_cache[u["id"]] = f"{u['first_name']} {u['last_name']}".strip()
        except Exception as e:
            logging.warning("user_names fail: %s", e)
            for u in uncached:
                _names_cache.setdefault(u, f"id{u}")

    return {u: _names_cache.get(u, f"id{u}") for u in clean}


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
