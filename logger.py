import logging
import sys
from config import LOG_PEER_ID


def setup():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        stream=sys.stdout,
    )


def log_punishment(vk, text):
    logging.info("PUNISH: %s", text.replace("\n", " | "))
    if LOG_PEER_ID:
        try:
            vk.messages.send(peer_id=LOG_PEER_ID, message=text, random_id=0)
        except Exception as e:
            logging.warning("log channel fail: %s", e)
