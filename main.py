import re
import time
import signal
import sys
import logging
import vk_api
from vk_api.bot_longpoll import VkBotLongPoll, VkBotEventType

from config import BOT_TOKEN, GROUP_ID, check_token
from database import conn, cur
from logger import setup
from utils import try_delete, send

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
from handlers.economy import (
    cmd_balance, cmd_daily, cmd_work, cmd_transfer,
)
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

setup()

if not check_token():
    sys.exit("❌ Токен не прошёл проверку")

vk_session = vk_api.VkApi(token=BOT_TOKEN)
vk = vk_session.get_api()
lp = VkBotLongPoll(vk_session, GROUP_ID)


def _cmd_id(vk_, msg, peer_id, from_id):
    send(
        vk_, peer_id,
        f"📍 peer_id: {peer_id}\n"
        f"🆔 chat_id: {peer_id - 2_000_000_000 if peer_id >= 2_000_000_000 else '—'}\n"
        f"👤 from_id: {from_id}",
    )


ROUTE = {
    "/id":    _cmd_id,
    "/help":  cmd_help,
    "/помощь": cmd_help,

    "/мут":      cmd_mute,      "/mute":     cmd_mute,
    "/unmute":   cmd_unmute,
    "/warn":     cmd_warn,      "/варн":     cmd_warn,
    "/warns":    cmd_warns,
    "/kick":     cmd_kick,      "/кик":      cmd_kick,
    "/ban":      cmd_ban,       "/бан":      cmd_ban,
    "/unban":    cmd_unban,     "/разбан":   cmd_unban,
    "/gban":     cmd_gban,      "/гбан":     cmd_gban,
    "/clear":    cmd_clear,     "/очистить": cmd_clear,
    "/zov":      cmd_zov,       "/зов":      cmd_zov,
    "/off":      cmd_off,
    "/start":    cmd_start,     "/старт":    cmd_start,
    "/rules":    cmd_rules,     "/правила":  cmd_rules,
    "/setrules": cmd_setrules,

    "/staff":   cmd_staff,      "/стафф":  cmd_staff,
    "/gstaff":  cmd_gstaff,
    "/roles":   cmd_roles,      "/звания": cmd_roles,
    "/grole":   cmd_grole,
    "/setrank": cmd_set_chat_rank,

    "/createpromo": cmd_createpromo,
    "/promo":       cmd_promo,

    "/admin":           admin_panel.cmd_admin,
    "/admin_chats":     admin_panel.cmd_admin_chats,
    "/admin_gbans":     admin_panel.cmd_admin_gbans,
    "/admin_unban":     admin_panel.cmd_admin_unban,
    "/admin_broadcast": admin_panel.cmd_admin_broadcast,

    "/баланс":  cmd_balance,    "/bal":   cmd_balance,
    "/daily":   cmd_daily,      "/дейли": cmd_daily,
    "/работа":  cmd_work,       "/work":  cmd_work,
    "/перевод": cmd_transfer,
    "/приз":    cmd_prize,
    "/бонус":   cmd_sub_bonus,

    "/магазин":          cmd_shop,
    "/магазин техника":  cmd_shop_tech,
    "/магазин авто":     cmd_shop_cars,
    "/магазин дома":     cmd_shop_houses,
    "/магазин бизнес":   cmd_shop_business,
    "/купить":           cmd_buy,
    "/продать":          cmd_sell,
    "/инв":              cmd_inventory,
    "/установить":       cmd_install,
    "/снять":            cmd_uninstall,

    "/дом":     cmd_house,
    "/бизнес":  cmd_business,
    "/казино":  cmd_casino,
    "/машина":  cmd_car,

    "/задания":          cmd_tasks,       "/tasks":   cmd_tasks,
    "/задание":          cmd_claim_tasks,
    "/задание забрать":  cmd_claim_tasks,
    "/недельные":        cmd_weeklies,    "/weeklies": cmd_weeklies,
    "/недзадание":       cmd_claim_weekly,
    "/квест":            cmd_quest,       "/quest":   cmd_quest,
    "/забратьквест":     cmd_claim_quest,
    "/квест забрать":    cmd_claim_quest,

    "/профиль":    cmd_profile,      "/profile":   cmd_profile,
    "/кто":        cmd_profile,
    "/топ":        cmd_top_balance,
    "/топквесты":  cmd_top_quests,
    "/топ неделя": cmd_top_weekly,
    "/топнеделя":  cmd_top_weekly,
    "/топ казино": cmd_top_casino,
    "/топказино":  cmd_top_casino,
}

# Упоминание самого сообщества в тексте: "[club123|@bot] /help" → "/help"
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
    if len(parts) >= 2:
        two = " ".join(parts[:2])
        if two in ROUTE:
            return two
    return parts[0]


def on_signal(signum, frame):
    logging.info("Получен сигнал %s — завершение", signum)
    try:
        conn.commit()
    except Exception:
        pass
    sys.exit(0)


signal.signal(signal.SIGTERM, on_signal)
signal.signal(signal.SIGINT, on_signal)

# Кэш известных чатов — чтобы не делать INSERT/commit на каждое сообщение
_known_chats = set()
cur.execute("SELECT peer_id FROM chats")
_known_chats.update(r[0] for r in cur.fetchall())

logging.info("🚀 Бот запущен (group_id=%s, chats=%s)", GROUP_ID, len(_known_chats))

while True:
    try:
        for event in lp.listen():
            if event.type != VkBotEventType.MESSAGE_NEW:
                continue

            _t0 = time.time()
            msg = event.object.message
            peer_id = msg["peer_id"]
            from_id = msg["from_id"]

            raw_text = msg.get("text", "").strip()
            text = _clean(raw_text)
            if text != raw_text:
                try:
                    msg["text"] = text
                except Exception:
                    pass
            low = text.lower()

            if peer_id not in _known_chats:
                cur.execute("INSERT OR IGNORE INTO chats (peer_id) VALUES (?)", (peer_id,))
                conn.commit()
                _known_chats.add(peer_id)

            if is_gbanned(from_id):
                try_delete(vk, msg["id"])
                continue

            cmd = _route(low)

            cur.execute("SELECT bot_enabled FROM chats WHERE peer_id=?", (peer_id,))
            row = cur.fetchone()
            if row and row[0] == 0 and cmd not in ("/start", "/старт"):
                continue

            if is_muted(peer_id, from_id):
                try_delete(vk, msg["id"])
                continue

            if not low.startswith("/") and not low.startswith("!"):
                track_event(from_id, "message", 1)

            handler = ROUTE.get(cmd)
            if handler:
                try:
                    handler(vk, msg, peer_id, from_id)
                except Exception as e:
                    logging.exception("Handler %s failed: %s", cmd, e)
                _dt = time.time() - _t0
                if _dt > 0.5:
                    logging.warning("SLOW handler cmd=%s took %.2fs", cmd, _dt)
                continue

            if rp.try_handle(vk, msg, peer_id, from_id):
                continue

            if low.startswith("/"):
                custom_cmd.try_handle(vk, msg, peer_id, from_id)

    except Exception as e:
        logging.exception("LongPoll error: %s", e)
