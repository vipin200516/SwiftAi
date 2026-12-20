
import json
import os
from pathlib import Path

import psycopg


MEMORY_FILE = Path(__file__).resolve().parent / "swiftai_memory.json"
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()


def get_connection():
    return psycopg.connect(DATABASE_URL, sslmode="require")


def initialize_database():
    if not DATABASE_URL:
        return

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS swiftai_memories (
                    id BIGSERIAL PRIMARY KEY,
                    information TEXT UNIQUE NOT NULL,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)


def load_memory():
    if DATABASE_URL:
        initialize_database()
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT information FROM swiftai_memories ORDER BY id"
                )
                return [row[0] for row in cursor.fetchall()]

    if not MEMORY_FILE.exists():
        return []

    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as file:
            memory = json.load(file)
        return memory if isinstance(memory, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def save_memory(memory):
    memory = memory[-100:]

    if DATABASE_URL:
        initialize_database()
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute("DELETE FROM swiftai_memories")
                for information in memory:
                    information = str(information).strip()
                    if information:
                        cursor.execute(
                            """
                            INSERT INTO swiftai_memories (information)
                            VALUES (%s)
                            ON CONFLICT (information) DO NOTHING
                            """,
                            (information,)
                        )
        return

    MEMORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(MEMORY_FILE, "w", encoding="utf-8") as file:
        json.dump(memory, file, indent=4, ensure_ascii=False)


def add_memory(information):
    information = information.strip()

    if not information:
        return False

    if DATABASE_URL:
        initialize_database()
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id FROM swiftai_memories
                    WHERE LOWER(information) = LOWER(%s)
                    """,
                    (information,)
                )
                if cursor.fetchone():
                    return False

                cursor.execute(
                    """
                    INSERT INTO swiftai_memories (information)
                    VALUES (%s)
                    ON CONFLICT (information) DO NOTHING
                    """,
                    (information,)
                )
        return True

    memory = load_memory()

    if information.lower() in [item.lower() for item in memory]:
        return False

    memory.append(information)
    save_memory(memory)
    return True


def delete_memory(information):
    if DATABASE_URL:
        initialize_database()
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    DELETE FROM swiftai_memories
                    WHERE LOWER(information) = LOWER(%s)
                    RETURNING id
                    """,
                    (information.strip(),)
                )
                return cursor.fetchone() is not None

    memory = load_memory()
    updated_memory = [
        item for item in memory
        if item.lower() != information.strip().lower()
    ]

    if len(updated_memory) == len(memory):
        return False

    save_memory(updated_memory)
    return True


def clear_memory():
    if DATABASE_URL:
        initialize_database()
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute("DELETE FROM swiftai_memories")
        return

    save_memory([])


def get_memory():
    return load_memory()
