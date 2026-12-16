import os
import sqlite3
from pathlib import Path

DATA_DIR = Path(os.environ.get("DATA_DIR", "/app/data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "bot.db"

conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30)
cur = conn.cursor()

cur.executescript("""
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    nick TEXT,
    balance INTEGER DEFAULT 0,
    global_rank INTEGER DEFAULT 0,
    clan_id INTEGER DEFAULT NULL
);

CREATE TABLE IF NOT EXISTS chats (
    peer_id INTEGER PRIMARY KEY,
    title TEXT DEFAULT '',
    owner_id INTEGER DEFAULT NULL,
    rules TEXT DEFAULT '',
    bot_enabled INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS chat_members (
    peer_id INTEGER,
    user_id INTEGER,
    rank INTEGER DEFAULT 0,
    muted_until INTEGER DEFAULT 0,
    PRIMARY KEY (peer_id, user_id)
);

CREATE TABLE IF NOT EXISTS global_bans (
    user_id INTEGER PRIMARY KEY,
    banned_by INTEGER,
    reason TEXT,
    banned_at INTEGER
);

CREATE TABLE IF NOT EXISTS warnings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    peer_id INTEGER,
    user_id INTEGER,
    warned_by INTEGER,
    reason TEXT,
    created_at INTEGER
);

CREATE TABLE IF NOT EXISTS promos (
    code TEXT PRIMARY KEY,
    created_by INTEGER,
    uses_left INTEGER,
    bonus INTEGER,
    created_at INTEGER
);

CREATE TABLE IF NOT EXISTS promo_uses (
    code TEXT,
    user_id INTEGER,
    used_at INTEGER,
    PRIMARY KEY (code, user_id)
);

CREATE TABLE IF NOT EXISTS custom_commands (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL,
    trigger TEXT NOT NULL,
    response TEXT NOT NULL,
    UNIQUE(owner_id, trigger)
);

CREATE TABLE IF NOT EXISTS cooldowns (
    user_id INTEGER,
    cmd TEXT,
    last_used INTEGER,
    PRIMARY KEY (user_id, cmd)
);

CREATE TABLE IF NOT EXISTS houses (
    house_id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL,
    type_key TEXT NOT NULL,
    level INTEGER DEFAULT 1,
    capacity INTEGER NOT NULL,
    bought_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS businesses (
    biz_id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL,
    type_key TEXT NOT NULL,
    level INTEGER DEFAULT 1,
    last_collect INTEGER NOT NULL,
    bought_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS inventory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    item_key TEXT NOT NULL,
    placed_in_house INTEGER DEFAULT NULL,
    installed INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS daily_tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    task_key TEXT,
    progress INTEGER DEFAULT 0,
    target INTEGER,
    reward INTEGER,
    completed INTEGER DEFAULT 0,
    claimed INTEGER DEFAULT 0,
    day INTEGER,
    UNIQUE(user_id, task_key, day)
);

CREATE TABLE IF NOT EXISTS weekly_tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    task_key TEXT,
    progress INTEGER DEFAULT 0,
    target INTEGER,
    reward INTEGER,
    completed INTEGER DEFAULT 0,
    claimed INTEGER DEFAULT 0,
    week INTEGER,
    UNIQUE(user_id, task_key, week)
);

CREATE TABLE IF NOT EXISTS quest_chains (
    user_id INTEGER PRIMARY KEY,
    current_day INTEGER DEFAULT 0,
    last_claim_day INTEGER DEFAULT 0,
    total_claimed INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS exclusive_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    item_key TEXT,
    granted_at INTEGER,
    UNIQUE(user_id, item_key)
);

CREATE TABLE IF NOT EXISTS sub_bonus (
    user_id INTEGER PRIMARY KEY,
    claimed_at INTEGER
);

CREATE TABLE IF NOT EXISTS pools (
    pool_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    creator_id INTEGER
);

CREATE TABLE IF NOT EXISTS pool_chats (
    pool_id INTEGER,
    peer_id INTEGER,
    PRIMARY KEY (pool_id, peer_id)
);

CREATE INDEX IF NOT EXISTS idx_members_peer_user ON chat_members(peer_id, user_id);
CREATE INDEX IF NOT EXISTS idx_members_rank ON chat_members(peer_id, rank);
CREATE INDEX IF NOT EXISTS idx_warn_user ON warnings(peer_id, user_id);
CREATE INDEX IF NOT EXISTS idx_cmd_owner ON custom_commands(owner_id, trigger);
CREATE INDEX IF NOT EXISTS idx_inv_user ON inventory(user_id);
CREATE INDEX IF NOT EXISTS idx_houses_own ON houses(owner_id);
CREATE INDEX IF NOT EXISTS idx_biz_own ON businesses(owner_id);
CREATE INDEX IF NOT EXISTS idx_tasks_user_day ON daily_tasks(user_id, day);
CREATE INDEX IF NOT EXISTS idx_weekly_user_week ON weekly_tasks(user_id, week);
""")
conn.commit()
