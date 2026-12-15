import os

os.environ.setdefault("GROUP_ID", "244238672")
os.environ.setdefault("CONFIRMATION_CODE", "52a99a89")
os.environ.setdefault("SECRET_KEY", "aaQ13axAPQEcczQa")

import re, time, random, queue, socket, logging, threading
import vk_api
from flask import Flask, request

from config import BOT_TOKEN, GROUP_ID, check_token
from database import conn, cur
from logger import setup
from utils import try_delete

# ... (все импорты handlers остаются как были) ...

socket.setdefaulttimeout(15)
setup()

try:
    cur.execute("PRAGMA busy_timeout=30000")
except Exception:
    pass

app = Flask(__name__)
CONFIRMATION_CODE = os.getenv("CONFIRMATION_CODE", "52a99a89")
SECRET_KEY = os.getenv("SECRET_KEY", "aaQ13axAPQEcczQa")

try:
    if not check_token():
        logging.warning("⚠️ Токен не прошёл проверку, но сервер запускается")
except Exception as e:
    logging.warning("⚠️ Проверка токена: %s", e)

vk_session = vk_api.VkApi(token=BOT_TOKEN)
_raw_vk = vk_session.get_api()


class _SafeMessages:
    def __init__(self, orig):
        self._orig = orig

    def __getattr__(self, name):
        return getattr(self._orig, name)

    def send(self, *args, **kwargs):
        global _last_send_ts
        with _send_lock:
            now = time.time()
            wait = 0.7 - (now - _last_send_ts)
            if wait > 0:
                time.sleep(wait)
            kwargs["random_id"] = random.randint(1, 2_147_483_647)
            for attempt in range(5):
                try:
                    res = self._orig.send(*args, **kwargs)
                    _last_send_ts = time.time()
                    return res
                except vk_api.VkApiError as e:
                    code = getattr(e, "code", None)
                    logging.warning("VK send error attempt=%s code=%s: %s", attempt, code, e)
                    if code in (6, 9, 10):
                        time.sleep(1.0 + attempt * 0.5)
                        continue
                    return None
                except Exception as e:
                    logging.warning("VK send exception: %s", e)
                    return None
            return None


class SafeVk:
    def __init__(self, raw):
        self._raw = raw

    def __getattr__(self, name):
        attr = getattr(self._raw, name)
        if name == "messages":
            return _SafeMessages(attr)
        return attr


_send_lock = threading.Lock()
_last_send_ts = 0.0
vk = SafeVk(_raw_vk)

# ... (весь остальной код: ROUTE, _clean, _route, handle_message_sync,
#      очередь, Flask-роуты — без изменений) ...
