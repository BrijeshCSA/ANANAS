import os

if not os.getenv("BOT_TOKEN"):
    for _k in ("VK_TOKEN", "TOKEN", "ACCESS_TOKEN", "VK_ACCESS_TOKEN", "vk_token", "token"):
        if os.getenv(_k):
            os.environ["BOT_TOKEN"] = os.getenv(_k)
            break

os.environ.setdefault("GROUP_ID", "244238672")
os.environ.setdefault("CONFIRMATION_CODE", "a03aa070")
os.environ.setdefault("SECRET_KEY", "aaQ13axAPQEcczQa")

import re
import time
import heapq
import random
import queue
import socket
import logging
import threading

import vk_api
from flask import Flask, request

from config import BOT_TOKEN, GROUP_ID, check_token
from database import conn, cur
from logger import setup
import utils as _utils

socket.setdefaulttimeout(15)
setup()

try:
    cur.execute("PRAGMA busy_timeout=30000")
except Exception:
    pass

app = Flask(__name__)

CONFIRMATION_CODE = os.getenv("CONFIRMATION_CODE", "a03aa070")
SECRET_KEY = os.getenv("SECRET_KEY", "aaQ13axAPQEcczQa")

try:
    if not check_token():
        logging.warning("⚠️ Токен не прошёл проверку, но сервер запускается")
except Exception as e:
    logging.warning("⚠️ Проверка токена: %s", e)

vk_session = vk_api.VkApi(token=BOT_TOKEN)
_raw_vk = vk_session.get_api()

# ── Очередь отправки с антифлудом 1.05 сек на один чат ──────
_out_heap = []
_out_lock = threading.Lock()
_out_event = threading.Event()
_peer_next_send = {}
_seq = 0


def _enqueue_send(peer_id: int, message: str, kw: dict):
    global _seq
    with _out_lock:
        now = time.time()
        ready = _peer_next_send.get(peer_id, 0)
        if ready < now:
            ready = now
        _peer_next_send[peer_id] = ready + 1.05
        _seq += 1
        heapq.heappush(_out_heap, (ready, _seq, peer_id, message, kw))
        _out_event.set()


def _sender_loop():
    while True:
        item = None
        with _out_lock:
            if _out_heap:
                ready, seq, peer_id, message, kw = _out_heap[0]
                if ready <= time.time():
                    item = heapq.heappop(_out_heap)
        if item is None:
            wait_time = 0.1
            with _out_lock:
                if _out_heap:
                    wait_time = max(0.01, min(0.5, _out_heap[0][0] - time.time()))
            _out_event.wait(wait_time)
            _out_event.clear()
            continue

        ready, seq, peer_id, message, kw = item
        kw["random_id"] = random.randint(1, 2_147_483_647)
        try:
            _raw_vk.messages.send(peer_id=peer_id, message=message, **kw)
        except Exception as e:
            logging.warning("send error peer=%s: %s", peer_id, e)


threading.Thread(target=_sender_loop, daemon=True).start()


# ── Фоновое пакетное получение имён ─────────────────────────
_names_cache = {}
_names_lock = threading.Lock()
_need_names = set()


def _names_fetcher():
    while True:
        time.sleep(0.05)
        with _names_lock:
            if not _need_names:
                continue
            batch = list(_need_names)[:100]
            _need_names.difference_update(batch)
        try:
            users = _raw_vk.users.get(
                user_ids=",".join(map(str, batch)),
                fields="first_name,last_name",
            )
            for u in users:
                _names_cache[u["id"]] = f"{u['first_name']} {u['last_name']}".strip()
        except Exception as e:
            logging.warning("batch users.get fail: %s", e)
            with _names_lock:
                for u in batch:
                    _names_cache.setdefault(u, f"id{u}")


threading.Thread(target=_names_fetcher, daemon=True).start()


def _fast_user_names(vk, uids) -> dict:
    clean = []
    for u in uids:
        try:
            iu = int(u)
        except (TypeError, ValueError):
            continue
        if iu > 0:
            clean.append(iu)
    with _names_lock:
        for u in clean:
            if u not in _names_cache:
                _need_names.add(u)
    return {u: _names_cache.get(u, f"id{u}") for u in clean}


def _fast_user_name(vk, uid: int) -> str:
    return _fast_user_names(vk, [uid]).get(uid, f"id{uid}")


def _fast_send(vk, peer_id, message, **kw):
    _enqueue_send(int(peer_id), str(message), dict(kw))
    return 1


def _fast_try_delete(vk, message_id):
    def _del():
        try:
            _raw_vk.messages.delete(message_ids=message_id, delete_for_all=1)
        except Exception:
            pass
    threading.Thread(target=_del, daemon=True).start()


# Подменяем utils ДО импорта handlers
_utils.send = _fast_send
_utils.user_name = _fast_user_name
_utils.user_names = _fast_user_names
_utils.try_delete = _fast_try_delete


# ── Обёртка vk для прямых вызовов vk.messages.send ──────────
class _SafeMessages:
    def __init__(self, orig):
        self._orig = orig

    def __getattr__(self, name):
        return getattr(self._orig, name)

    def send(self, *args, **kwargs):
        if args and len(args) >= 2:
            peer_id = args[0]
            message = args[1]
        else:
            peer_id = kwargs.get("peer_id")
            message = kwargs.get("message")
        if peer_id and message is not None:
            kw = dict(kwargs)
            kw.pop("peer_id", None)
            kw.pop("message", None)
            _enqueue_send(int(peer_id), str(message), kw)
            return 1
        return self._orig.send(*args, **kwargs)


class SafeVk:
    def __init__(self, raw):
        self._raw = raw

    def __getattr__(self, name):
        attr = getattr(self._raw, name)
        if name == "messages":
            return _SafeMessages(attr)
        return attr


vk = SafeVk(_raw_vk)

# ── Импорт обработчиков после подмены utils ─────────────────
from handlers.help import cmd_help
from handlers.punish import (
    is_muted, is_gbanned, cmd_mute, cmd_unmute, cmd_warn, cmd_warns,
    cmd_kick, cmd_ban, cmd_unban, cmd_gban,
)
from handlers.moderation import (
    cmd_clear, cmd_zov, cmd_off, cmd_start, cmd_rules, cmd_setrules,
)
from handlers.staff import (
    cmd_staff, cmd_gstaff, cmd_roles, cmd_grole, cmd_set_chat_rank,
)
from handlers.promos import cmd_createpromo, cmd_promo
from handlers.economy import cmd_balance, cmd_daily, cmd_work, cmd_transfer
from handlers.shop import (
    cmd_shop, cmd_shop_tech, cmd_shop_cars, cmd_shop_houses, cmd_shop_business,
    cmd_buy, cmd_sell, cmd_inventory,
)
from handlers.houses import cmd_house, cmd_install, cmd_uninstall
from handlers.businesses import cmd_business
from handlers.casino import cmd_casino
from handlers.cars import cmd_car
from handlers.tasks import (
    cmd_tasks, cmd_claim_tasks, cmd_prize, cmd_sub_bonus, track_event,
)
from handlers.weekly import cmd_weeklies, cmd_claim_weekly
from handlers.quests import cmd_quest, cmd_claim_quest
from handlers.profile import cmd_profile
from handlers.leaderboard import (
    cmd_top_balance, cmd_top_quests, cmd_top_weekly, cmd_top_casino,
)
from handlers import admin_panel, rp, custom_cmd

msg_queue = queue.Queue()
_known_chats = set()


def _cmd_id(vk_, msg, peer_id, from_id):
    vk_.messages.send(
        peer_id=peer_id,
        message=(
            f"📍 peer_id: {peer_id}\n"
            f"🆔 chat_id: {peer_id - 2_000_000_000 if peer_id >= 2_000_000_000 else '—'}\n"
            f"👤 from_id: {from_id}"
        ),
    )


ROUTE = {
    "/id": _cmd_id,
    "/help": cmd_help,
    "/помощь": cmd_help,

    "/мут": cmd_mute, "/mute": cmd_mute,
    "/unmute": cmd_unmute,
    "/warn": cmd_warn, "/варн": cmd_warn,
    "/warns": cmd_warns,
    "/kick": cmd_kick, "/кик": cmd_kick,
    "/ban": cmd_ban, "/бан": cmd_ban,
    "/unban": cmd_unban, "/разбан": cmd_unban,
    "/gban": cmd_gban, "/гбан": cmd_gban,
    "/clear": cmd_clear, "/очистить": cmd_clear,
    "/zov": cmd_zov, "/зов": cmd_zov,
    "/off": cmd_off,
    "/start": cmd_start, "/старт": cmd_start,
    "/rules": cmd_rules, "/правила": cmd_rules,
    "/setrules": cmd_setrules,

    "/staff": cmd_staff, "/стафф": cmd_staff,
    "/gstaff": cmd_gstaff,
    "/roles": cmd_roles, "/звания": cmd_roles,
    "/grole": cmd_grole,
    "/setrank": cmd_set_chat_rank,

    "/createpromo": cmd_createpromo,
    "/promo": cmd_promo,

    "/admin": admin_panel.cmd_admin,
    "/admin_chats": admin_panel.cmd_admin_chats,
    "/admin_gbans": admin_panel.cmd_admin_gbans,
    "/admin_unban": admin_panel.cmd_admin_unban,
    "/admin_broadcast": admin_panel.cmd_admin_broadcast,

    "/баланс": cmd_balance, "/bal": cmd_balance,
    "/daily": cmd_daily, "/дейли": cmd_daily,
    "/работа": cmd_work, "/work": cmd_work,
    "/перевод": cmd_transfer,
    "/приз": cmd_prize,
    "/бонус": cmd_sub_bonus,

    "/магазин": cmd_shop,
    "/магазин техника": cmd_shop_tech,
    "/магазин авто": cmd_shop_cars,
    "/магазин дома": cmd_shop_houses,
    "/магазин бизнес": cmd_shop_business,
    "/купить": cmd_buy,
    "/продать": cmd_sell,
    "/инв": cmd_inventory,
    "/установить": cmd_install,
    "/снять": cmd_uninstall,

    "/дом": cmd_house,
    "/бизнес": cmd_business,
    "/казино": cmd_casino,
    "/машина": cmd_car,

    "/задания": cmd_tasks, "/tasks": cmd_tasks,
    "/задание": cmd_claim_tasks,
    "/задание забрать": cmd_claim_tasks,
    "/недельные": cmd_weeklies, "/weeklies": cmd_weeklies,
    "/недзадание": cmd_claim_weekly,
    "/квест": cmd_quest, "/quest": cmd_quest,
    "/забратьквест": cmd_claim_quest,
    "/квест забрать": cmd_claim_quest,

    "/профиль": cmd_profile, "/profile": cmd_profile,
    "/кто": cmd_profile,
    "/топ": cmd_top_balance,
    "/топквесты": cmd_top_quests,
    "/топ неделя": cmd_top_weekly,
    "/топнеделя": cmd_top_weekly,
    "/топ казино": cmd_top_casino,
    "/топказино": cmd_top_casino,
}

_OWN_MENTION_RE = re.compile(
    r"\[(?:club|public)" + str(GROUP_ID) + r"\|[^\]]+\]",
    re.IGNORECASE,
)


def _clean(text: str) -> str:
    return _OWN_MENTION_RE.sub("", text).strip()


def _route(text_low: str) -> str:
    parts = text_low.split()
    if not parts:
        return ""
    if len(parts) >= 2 and " ".join(parts[:2]) in ROUTE:
        return " ".join(parts[:2])
    return parts[0]


def handle_message_sync(msg):
    try:
        _t0 = time.time()
        peer_id = msg["peer_id"]
        from_id = msg["from_id"]

        raw_text = msg.get("text", "").strip()
        text = _clean(raw_text)

        if text.lower().startswith("/рп "):
            text = text[1:]

        msg["text"] = text
        low = text.lower()

        if peer_id not in _known_chats:
            cur.execute("INSERT OR IGNORE INTO chats (peer_id) VALUES (?)", (peer_id,))
            conn.commit()
            _known_chats.add(peer_id)

        if is_gbanned(from_id):
            _fast_try_delete(vk, msg["id"])
            return

        cmd = _route(low)

        cur.execute("SELECT bot_enabled FROM chats WHERE peer_id=?", (peer_id,))
        row = cur.fetchone()
        if row and row[0] == 0 and cmd not in ("/start", "/старт"):
            return

        if is_muted(peer_id, from_id):
            _fast_try_delete(vk, msg["id"])
            return

        if not low.startswith("/") and not low.startswith("!"):
            track_event(from_id, "message", 1)

        handler = ROUTE.get(cmd)
        if handler:
            try:
                handler(vk, msg, peer_id, from_id)
            except Exception:
                logging.exception("Handler %s failed", cmd)
            dt = time.time() - _t0
            if dt > 0.5:
                logging.warning("SLOW handler cmd=%s took %.2fs", cmd, dt)
            return

        if rp.try_handle(vk, msg, peer_id, from_id):
            return

        if low.startswith("/"):
            custom_cmd.try_handle(vk, msg, peer_id, from_id)
    except Exception:
        logging.exception("handle_message_sync failed")


def _worker():
    while True:
        msg = msg_queue.get()
        try:
            handle_message_sync(msg)
        finally:
            msg_queue.task_done()


threading.Thread(target=_worker, daemon=True).start()


@app.route("/", methods=["GET"])
@app.route("/webhook", methods=["GET"])
def health():
    return "Bot is running", 200


@app.route("/", methods=["POST"])
@app.route("/webhook", methods=["POST"])
def callback():
    data = request.get_json(force=True, silent=True) or {}

    if SECRET_KEY and data.get("secret") and data.get("secret") != SECRET_KEY:
        return "forbidden", 403

    etype = data.get("type")

    if etype == "confirmation":
        return CONFIRMATION_CODE, 200

    if etype == "message_new":
        msg = data.get("object", {}).get("message")
        if msg and not msg.get("out"):
            msg_queue.put(msg)

    return "ok", 200


if __name__ == "__main__":
    cur.execute("SELECT peer_id FROM chats")
    _known_chats.update(r[0] for r in cur.fetchall())

    port = int(os.getenv("PORT") or os.getenv("SERVER_PORT") or 5000)
    logging.info("🌐 Flask запущен на 0.0.0.0:%s", port)
    app.run(host="0.0.0.0", port=port, threaded=True, use_reloader=False)
