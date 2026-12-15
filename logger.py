import logging
import random
import sys
import threading
from config import LOG_PEER_ID


def setup():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        stream=sys.stdout,
    )


def _send_log(vk, text):
    try:
        vk.messages.send(
            peer_id=LOG_PEER_ID,
            message=text,
            random_id=random.randint(1, 2**31 - 1),
        )
    except Exception as e:
        logging.warning("log channel fail: %s", e)


def log_punishment(vk, text):
    logging.info("PUNISH: %s", text.replace("\n", " | "))
    if LOG_PEER_ID:
        threading.Thread(target=_send_log, args=(vk, text), daemon=True).start()
