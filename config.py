import os
import sys
import logging
import vk_api

# ── ВПИШИ СВОЙ VK ID СЮДА (можно несколько через запятую) ───
OWNER_IDS = {200008189766}
# ────────────────────────────────────────────────────────────

BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    for _k in ("VK_TOKEN", "TOKEN", "ACCESS_TOKEN", "VK_ACCESS_TOKEN"):
        if os.getenv(_k):
            BOT_TOKEN = os.getenv(_k)
            break

GROUP_ID_RAW = os.getenv("GROUP_ID", "244238672")
if not BOT_TOKEN:
    sys.exit("❌ BOT_TOKEN не задан в переменных окружения Bothost")

try:
    GROUP_ID = int(GROUP_ID_RAW)
except ValueError:
    sys.exit(f"❌ GROUP_ID должен быть числом, получено: {GROUP_ID_RAW!r}")

if GROUP_ID <= 0:
    sys.exit("❌ GROUP_ID не задан")

LOG_PEER_ID = int(os.getenv("LOG_PEER_ID", "0") or 0)

_raw_admins = ",".join([
    os.getenv("ADMIN_IDS", ""),
    os.getenv("ADMIN_ID", ""),
    os.getenv("OWNER_ID", ""),
    os.getenv("OWNER_IDS", ""),
])
ADMIN_IDS = {int(x.strip()) for x in _raw_admins.split(",") if x.strip().isdigit()}
ADMIN_IDS.update(OWNER_IDS)


def check_token() -> bool:
    try:
        vk = vk_api.VkApi(token=BOT_TOKEN).get_api()
        vk.groups.getById(group_id=GROUP_ID)
        return True
    except vk_api.AuthError:
        return False
    except vk_api.VkApiError as e:
        if e.code == 5:
            return False
        logging.warning("⚠️ VK API %s: %s", e.code, e)
        return True
    except Exception as e:
        logging.error("❌ Ошибка проверки токена: %s", e)
        return False
