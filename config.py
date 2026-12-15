import os
import sys
import logging
import vk_api

BOT_TOKEN = os.getenv("BOT_TOKEN")
GROUP_ID_RAW = os.getenv("GROUP_ID", "0")

if not BOT_TOKEN:
    sys.exit("❌ BOT_TOKEN не задан в переменных окружения Bothost")

try:
    GROUP_ID = int(GROUP_ID_RAW)
except ValueError:
    sys.exit(f"❌ GROUP_ID должен быть числом, получено: {GROUP_ID_RAW!r}")

if GROUP_ID <= 0:
    sys.exit("❌ GROUP_ID не задан. Укажите ID сообщества в Bothost")

LOG_PEER_ID = int(os.getenv("LOG_PEER_ID", "0") or 0)
ADMIN_IDS = {int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()}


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
