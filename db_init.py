import sqlite3
import os
import yaml
import json
import sys

def base_path():
    if hasattr(sys, '_MEIPASS'):
        # Running inside PyInstaller onefile EXE
        return os.path.dirname(sys.executable)
    else:
        # Running normally from .py
        return os.path.dirname(os.path.abspath(__file__))

APP_DIR = base_path()
CONFIG_FILE = os.path.join(APP_DIR, "config.yaml")
DB_NAME = os.path.join(APP_DIR, "accounts.db")


# ------------------------------
# CREATE / CONNECT TO DATABASE
# ------------------------------
def create_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # Accounts table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_key TEXT UNIQUE
        )
    """)

    # Groups table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS groups (
            id TEXT PRIMARY KEY,        -- Facebook group ID
            account_id INTEGER,
            FOREIGN KEY (account_id) REFERENCES accounts(id)
        )
    """)

    # Posts table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id TEXT,
            account_id INTEGER,
            url TEXT,
            FOREIGN KEY (group_id) REFERENCES groups(id), 
            FOREIGN KEY (account_id) REFERENCES accounts(id)
        )
    """)

    # Last comments table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS last_comments (
            post_id TEXT PRIMARY KEY,
            account_id INTEGER,
            last_comment TEXT,
            FOREIGN KEY (post_id) REFERENCES posts(id),
            FOREIGN KEY (account_id) REFERENCES accounts(id)
        )
    """)

    conn.commit()
    conn.close()

# ------------------------------
# Populate DB from config.yaml
# ------------------------------
def populate_db_from_config():
    if not os.path.exists(CONFIG_FILE):
        return

    with open(CONFIG_FILE, 'r') as f:
        config = yaml.safe_load(f)

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    for account_key, data in config.items():
        # Add account if not exists
        cursor.execute("SELECT id FROM accounts WHERE account_key=?", (account_key,))
        row = cursor.fetchone()
        if row is None:
            cursor.execute("INSERT INTO accounts(account_key) VALUES(?)", (account_key,))
            account_id = cursor.lastrowid
        else:
            account_id = row[0]

        # Add groups
        group_list = data.get("group_id", [])
        for group_id in group_list:
            cursor.execute(
                "INSERT OR IGNORE INTO groups(id, account_id) VALUES(?, ?)",
                (str(group_id), account_id)
            )

    conn.commit()
    conn.close()

# ------------------------------
# Get last saved post URL for account/group
# ------------------------------
def get_last_post_url(account_key, group_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # Resolve numeric account_id
    cursor.execute("SELECT id FROM accounts WHERE account_key=?", (account_key,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return None
    account_id = row[0]

    cursor.execute("""
        SELECT url FROM posts
        WHERE group_id = ? AND account_id = ?
        ORDER BY id DESC
        LIMIT 1
    """, (group_id, account_id))

    row = cursor.fetchone()
    conn.close()
    return row[0] if row else None

# ------------------------------
# Add posts under a group
# ------------------------------
def add_post_url_under_group_id(account_key, group_id, links):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # Resolve numeric account_id
    cursor.execute("SELECT id FROM accounts WHERE account_key=?", (account_key,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return
    account_id = row[0]

    for link in links:
        cursor.execute(
            "INSERT OR IGNORE INTO posts(group_id, account_id, url) VALUES (?, ?, ?)",
            (group_id, account_id, link)
        )

    conn.commit()
    conn.close()

# ------------------------------
# Get all posts for a group
# ------------------------------
def get_post_urls(account_key, group_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM accounts WHERE account_key=?", (account_key,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return
    account_id = row[0]

    cursor.execute("SELECT url FROM posts WHERE group_id=? AND account_id=?", (group_id, account_id))
    rows = cursor.fetchall()
    conn.close()
    return [r[0] for r in rows]

# ------------------------------
# Add or update last comment
# ------------------------------
def add_last_comment(url, account_key, username, comment_text):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # Resolve numeric account_id
    cursor.execute("SELECT id FROM accounts WHERE account_key=?", (account_key,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return
    account_id = row[0]

    cursor.execute(
        "SELECT id FROM posts WHERE url LIKE ? AND account_id=?",
        (f"{url}%", account_id)
    )
    row = cursor.fetchone()
    if not row:
        conn.close()

        return
    post_id = row[0]

    comment_data = json.dumps([username, comment_text])

    cursor.execute("""
        DELETE FROM last_comments
        WHERE post_id=? AND account_id=?
    """, (post_id, account_id))

    cursor.execute("""
        INSERT INTO last_comments(post_id, account_id, last_comment)
        VALUES (?, ?, ?)
    """, (post_id, account_id, comment_data))

    conn.commit()
    conn.close()


# ------------------------------
# Get last comment for a post
# ------------------------------
def get_last_comment(url, account_key):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM accounts WHERE account_key=?", (account_key,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return
    account_id = row[0]

    cursor.execute(
        "SELECT id FROM posts WHERE url LIKE ? AND account_id=?",
        (f"{url}%", account_id)
    )

    row = cursor.fetchone()
    if not row:
        conn.close()
        return None

    post_id = row[0]

    cursor.execute("""
        SELECT last_comment
        FROM last_comments
        WHERE post_id = ? AND account_id = ?
    """, (post_id, account_id))

    rows = cursor.fetchall()
    conn.close()
    return [r[0] for r in rows]


# ------------------------------
# Safe initializer
# ------------------------------
def init_db_if_missing():
    if not os.path.exists(DB_NAME):
        create_db()
        populate_db_from_config()

    else:
        populate_db_from_config()
