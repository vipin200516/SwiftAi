
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

BASE_DIR = Path(__file__).resolve().parent.parent
DB_DIR = BASE_DIR / "database"
DB_DIR.mkdir(exist_ok=True)

DB_PATH = DB_DIR / "swiftai.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def initialize_database():
    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS chats (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                FOREIGN KEY(chat_id)
                    REFERENCES chats(id) ON DELETE CASCADE
            )
        """)


def save_conversation(chat_id, title, messages):

    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as conn:

        conn.execute(
            "PRAGMA foreign_keys=ON"
        )

        conn.execute("""
            INSERT INTO chats (id, title, created_at, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                title = excluded.title,
                updated_at = excluded.updated_at
        """, (chat_id, title, now, now))

        conn.execute(
            "DELETE FROM messages WHERE chat_id = ?",
            (chat_id,)
        )

        conn.executemany("""
            INSERT INTO messages (chat_id, role, content)
            VALUES (?, ?, ?)
        """, [
            (chat_id, msg.role, msg.content)
            for msg in messages
        ])


def get_all_chats():

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT id, title, created_at, updated_at
            FROM chats
            ORDER BY updated_at DESC
        """).fetchall()

        return [dict(row) for row in rows]


def get_conversation(chat_id):

    with get_connection() as conn:

        chat = conn.execute("""
            SELECT id, title, created_at, updated_at
            FROM chats
            WHERE id = ?
        """, (chat_id,)).fetchone()

        if chat is None:
            return None

        messages = conn.execute("""
            SELECT role, content
            FROM messages
            WHERE chat_id = ?
            ORDER BY id ASC
        """, (chat_id,)).fetchall()

        return {
            **dict(chat),
            "messages": [dict(msg) for msg in messages]
        }


def delete_conversation(chat_id):

    with get_connection() as conn:

        conn.execute("PRAGMA foreign_keys=ON")

        cursor = conn.execute(
            "DELETE FROM chats WHERE id = ?",
            (chat_id,)
        )

        return cursor.rowcount > 0


initialize_database()
