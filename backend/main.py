
import asyncio
import json
import re
from pathlib import Path
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.database import (
    save_conversation,
    get_all_chats,
    get_conversation,
    delete_conversation
)

from backend.memory import (
    add_memory,
    get_memory,
    delete_memory,
    clear_memory
)


app = FastAPI(
    title="SwiftAI Offline Chatbot",
    version="1.3.0"
)

MODEL = "qwen2.5:0.5b"

OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
OLLAMA_TAGS_URL = "http://127.0.0.1:11434/api/tags"

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

SYSTEM_PROMPT = """
You are SwiftAI, a helpful AI assistant.
Give accurate and useful answers.
Use simple English.
Keep answers concise but informative.
Explain programming concepts clearly.
Use saved memory when relevant.
Never invent personal information.
"""

pending_memory = None


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    messages: list[Message]


class SaveChatRequest(BaseModel):
    id: int
    title: str
    messages: list[Message]


class MemoryRequest(BaseModel):
    information: str


# =====================================
# INTERNET AND OLLAMA DETECTION
# =====================================

async def check_internet():

    try:
        async with httpx.AsyncClient(
            timeout=3.0,
            follow_redirects=True
        ) as client:

            response = await client.get(
                "https://www.google.com/generate_204"
            )

            return response.status_code < 500

    except httpx.HTTPError:
        return False


async def check_ollama():

    try:
        async with httpx.AsyncClient(
            timeout=3.0
        ) as client:

            response = await client.get(
                OLLAMA_TAGS_URL
            )

            response.raise_for_status()

            models = response.json().get(
                "models", []
            )

            installed = any(
                model.get("name") == MODEL
                for model in models
            )

            return {
                "connected": True,
                "model_installed": installed
            }

    except (httpx.HTTPError, ValueError):

        return {
            "connected": False,
            "model_installed": False
        }


async def get_system_status():

    internet_available, ollama_status = await asyncio.gather(
        check_internet(),
        check_ollama()
    )

    ollama_connected = ollama_status["connected"]

    return {
        "status": (
            "online" if ollama_connected else "offline"
        ),
        "internet_available": internet_available,
        "internet": (
            "connected"
            if internet_available
            else "disconnected"
        ),
        "ollama": (
            "connected"
            if ollama_connected
            else "disconnected"
        ),
        "model": MODEL,
        "model_installed": ollama_status["model_installed"],
        "ai_mode": "local"
    }


# =====================================
# TEXT RESPONSE
# =====================================

def text_response(message):

    async def generate():
        yield message

    return StreamingResponse(
        generate(),
        media_type="text/plain"
    )


# =====================================
# MEMORY DETECTION
# =====================================

def detect_memory_candidate(message):

    patterns = [
        r"^i am .{5,150}$",
        r"^i'm .{5,150}$",
        r"^i work as .{3,150}$",
        r"^i work at .{3,150}$",
        r"^i study .{3,150}$",
        r"^i am learning .{3,150}$",
        r"^my goal is .{5,150}$",
        r"^my profession is .{3,150}$",
        r"^i want to become .{3,150}$",
        r"^i am building .{3,150}$",
        r"^my name is .{2,100}$",
        r"^i prefer .{3,150}$",
        r"^i like .{3,150}$",
        r"^i live in .{3,150}$",
        r"^i use .{3,150}$",
        r"^my project is .{3,150}$",
        r"^i have experience in .{3,150}$",
        r"^i am interested in .{3,150}$",
        r"^i want to learn .{3,150}$",
        r"^my favorite .{3,150}$"
    ]

    message = message.strip()

    for pattern in patterns:

        if re.match(pattern, message, re.IGNORECASE):
            return message

    return None


# =====================================
# HOME
# =====================================

@app.get("/")
async def home():

    return {
        "application": "SwiftAI",
        "status": "running"
    }


# =====================================
# HEALTH AND STATUS
# =====================================

@app.get("/health")
async def health():

    return await get_system_status()


@app.get("/api/status")
async def api_status():

    return await get_system_status()


# =====================================
# CHAT API
# =====================================

@app.post("/api/chat")
async def chat(request: ChatRequest):

    global pending_memory

    if not request.messages:

        raise HTTPException(
            status_code=400,
            detail="Please enter a message."
        )

    user_message = request.messages[-1].content.strip()
    lower_message = user_message.lower()

    # Memory confirmation

    if pending_memory is not None:

        if lower_message in [
            "yes",
            "yes remember it",
            "yes remember that",
            "save it",
            "remember it",
            "sure",
            "yes please"
        ]:

            information = pending_memory
            pending_memory = None

            if add_memory(information):

                return text_response(
                    "Saved successfully! I will remember: "
                    + information
                )

            return text_response(
                "That information is already saved."
            )

        if lower_message in [
            "no",
            "no thanks",
            "don't remember",
            "do not remember",
            "cancel"
        ]:

            pending_memory = None

            return text_response(
                "Okay! I won't save that information."
            )

        pending_memory = None

    # Manual memory saving

    remember_prefix = "remember that "

    if lower_message.startswith(remember_prefix):

        information = user_message[len(remember_prefix):].strip()

        if not information:

            return text_response(
                "Please tell me what you want me to remember."
            )

        if add_memory(information):

            return text_response(
                "I have saved that information in my memory."
            )

        return text_response(
            "That information is already saved."
        )

    # Recall memory

    recall_questions = [
        "what do you remember about me?",
        "what do you remember?",
        "show my memory",
        "show what you remember"
    ]

    if lower_message in recall_questions:

        memory = get_memory()

        if not memory:

            return text_response(
                "I don't have any saved information yet."
            )

        memory_text = "\n".join(
            f"- {item}" for item in memory
        )

        return text_response(
            "Here is what I remember:\n" + memory_text
        )

    # Forget specific memory

    forget_prefix = "forget that "

    if lower_message.startswith(forget_prefix):

        information = user_message[len(forget_prefix):].strip()

        if delete_memory(information):

            return text_response(
                "I have removed that information from my memory."
            )

        return text_response(
            "I couldn't find that information in my memory."
        )

    # Clear all memory

    if lower_message in [
        "clear all memory",
        "forget everything you remember"
    ]:

        clear_memory()

        return text_response(
            "All saved SwiftAI memory has been cleared."
        )

    # Automatic memory detection

    candidate = detect_memory_candidate(user_message)

    if candidate:

        if candidate.lower() not in [
            item.lower() for item in get_memory()
        ]:

            pending_memory = candidate

            return text_response(
                "That sounds useful to remember. "
                "Would you like me to save this information? "
                "Reply yes or no.\n\n"
                + candidate
            )

    # Prepare conversation context

    recent_messages = request.messages[-8:]

    memory = get_memory()

    memory_text = "\n".join(
        f"- {item}" for item in memory
    )

    system_message = SYSTEM_PROMPT

    if memory_text:

        system_message += (
            "\n\nSaved information about the user:\n"
            + memory_text[:4000]
        )

    messages = [
        {
            "role": "system",
            "content": system_message
        }
    ]

    for message in recent_messages:

        messages.append({
            "role": message.role,
            "content": message.content[:4000]
        })

    payload = {
        "model": MODEL,
        "messages": messages,
        "stream": True,
        "keep_alive": "30m",
        "options": {
            "num_ctx": 2048,
            "num_predict": 96,
            "num_thread": 4,
            "temperature": 0.3
        }
    }

    # Stream local Ollama response

    async def generate():

        try:

            timeout = httpx.Timeout(
                connect=5.0,
                read=120.0,
                write=10.0,
                pool=5.0
            )

            async with httpx.AsyncClient(
                timeout=timeout
            ) as client:

                async with client.stream(
                    "POST",
                    OLLAMA_URL,
                    json=payload
                ) as response:

                    response.raise_for_status()

                    async for line in response.aiter_lines():

                        if not line:
                            continue

                        data = json.loads(line)

                        if "error" in data:

                            yield "\nAI Error: " + data["error"]
                            break

                        content = data.get(
                            "message", {}
                        ).get("content", "")

                        if content:
                            yield content

                        if data.get("done"):
                            break

        except httpx.ConnectError:

            yield "\nError: Ollama is not running."

        except httpx.HTTPStatusError:

            yield "\nError: Ollama returned an unsuccessful response."

        except httpx.TimeoutException:

            yield "\nError: AI response timed out."

        except Exception:

            yield "\nError: Something went wrong."

    return StreamingResponse(
        generate(),
        media_type="text/plain",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )


# =====================================
# MEMORY APIs
# =====================================

@app.get("/api/memory")
async def list_memory():

    return {
        "memory": get_memory()
    }


@app.post("/api/memory")
async def create_memory(request: MemoryRequest):

    if not request.information.strip():

        raise HTTPException(
            status_code=400,
            detail="Memory cannot be empty."
        )

    saved = add_memory(request.information)

    return {
        "success": saved,
        "memory": get_memory()
    }


@app.delete("/api/memory")
async def remove_all_memory():

    clear_memory()

    return {
        "success": True,
        "message": "All memory cleared."
    }


@app.delete("/api/memory/item")
async def remove_memory_item(information: str):

    deleted = delete_memory(information)

    return {
        "success": deleted,
        "memory": get_memory()
    }


# =====================================
# CONVERSATION APIs
# =====================================

@app.get("/api/chats")
async def list_chats():

    return get_all_chats()


@app.post("/api/chats")
async def create_chat(request: SaveChatRequest):

    if not request.messages:

        raise HTTPException(
            status_code=400,
            detail="Cannot save an empty conversation."
        )

    if len(request.messages) > 500:

        raise HTTPException(
            status_code=400,
            detail="Conversation is too long."
        )

    save_conversation(
        request.id,
        request.title[:100],
        request.messages
    )

    return {
        "success": True,
        "message": "Conversation saved."
    }


@app.get("/api/chats/{chat_id}")
async def load_chat(chat_id: int):

    conversation = get_conversation(chat_id)

    if conversation is None:

        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    return conversation


@app.delete("/api/chats/{chat_id}")
async def remove_chat(chat_id: int):

    deleted = delete_conversation(chat_id)

    if not deleted:

        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    return {
        "success": True,
        "message": "Conversation deleted."
    }


# =====================================
# FRONTEND
# =====================================

if not FRONTEND_DIR.is_dir():

    raise RuntimeError(
        f"Frontend folder not found: {FRONTEND_DIR}"
    )


app.mount(
    "/static",
    StaticFiles(directory=FRONTEND_DIR),
    name="static"
)


@app.get("/app")
async def frontend():

    return FileResponse(
        FRONTEND_DIR / "index.html"
    )
