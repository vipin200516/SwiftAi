import json
from pathlib import Path


MEMORY_FILE = Path(__file__).resolve().parent / "swiftai_memory.json"


def load_memory():

    if not MEMORY_FILE.exists():
        return []

    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as file:
            memory = json.load(file)

        return memory if isinstance(memory, list) else []

    except (json.JSONDecodeError, OSError):
        return []


def save_memory(memory):

    MEMORY_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(MEMORY_FILE, "w", encoding="utf-8") as file:
        json.dump(
            memory,
            file,
            indent=4,
            ensure_ascii=False
        )


def add_memory(information):

    information = information.strip()

    if not information:
        return False

    memory = load_memory()

    if information.lower() in [
        item.lower() for item in memory
    ]:
        return False

    memory.append(information)

    # Keep memory limited to 100 entries
    memory = memory[-100:]

    save_memory(memory)

    return True


def delete_memory(information):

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

    save_memory([])


def get_memory():

    return load_memory()