
import os
import json
import re
from pathlib import Path
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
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
    title="SwiftAI",
    version="2.0.0"
)

# =====================================
# CONFIGURATION
# =====================================

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv(
    "GROQ_MODEL",
    "openai/gpt-oss-120b"
)

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "Frontend"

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


# =====================================
# CORS
# =====================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://vipin200516.github.io",
        "http://127.0.0.1:8000",
        "http://localhost:8000"
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"]
)


# =====================================
# REQUEST MODELS
# =====================================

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
# STATUS
# =====================================

@app.get("/")
async def home():
    return {
        "application": "SwiftAI",
        "status": "running"
    }


@app.get("/health")
async def health():
    return {
        "status": "online",
        "ai_provider": "groq",
        "model": GROQ_MODEL,
        "api_configured": bool(GROQ_API_KEY)
    }


@app.get("/api/status")
async def api_status():
    configured = bool(GROQ_API_KEY)

    return {
        "status": "online" if configured else "offline",
        "internet_available": configured,
        "internet": "connected" if configured else "disconnected",
        "ollama": "not_used",
        "model": GROQ_MODEL,
        "model_installed": configured,
        "ai_mode": "cloud",
        "provider": "groq"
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
# CHAT API - GROQ
# =====================================

@app.post("/api/chat")
async def chat(request: ChatRequest):

    global pending_memory

    if not request.messages:
        raise HTTPException(
            status_code=400,
            detail="Please enter a message."
        )

    if not GROQ_API_KEY:
        raise HTTPException(
            status_code=503,
            detail="Groq API key is not configured."
        )

    user_message = request.messages[-1].content.strip()
    lower_message = user_message.lower()

    # Memory confirmation

    if pending_memory is not None:

        if lower_message in [
            "yes", "yes remember it",
            "yes remember that", "save it",
            "remember it", "sure", "yes please"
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
            "no", "no thanks",
            "don't remember", "do not remember",
            "cancel"
        ]:

            pending_memory = None

            return text_response(
                "Okay! I won't save that information."
            )

        pending_memory = None

    # Manual memory saving

    prefix = "remember that "

    if lower_message.startswith(prefix):

        information = user_message[len(prefix):].strip()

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

        return text_response(
            "Here is what I remember:\n" +
            "\n".join(f"- {item}" for item in memory)
        )

    # Forget memory

    prefix = "forget that "

    if lower_message.startswith(prefix):

        information = user_message[len(prefix):].strip()

        if delete_memory(information):
            return text_response(
                "I have removed that information from my memory."
            )

        return text_response(
            "I couldn't find that information in my memory."
        )

    # Clear memory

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
                "Reply yes or no.\n\n" + candidate
            )

    # Prepare messages

    recent_messages = request.messages[-8:]
    memory = get_memory()

    system_message = SYSTEM_PROMPT

    if memory:

        system_message += (
            "\n\nSaved information about the user:\n" +
            "\n".join(f"- {item}" for item in memory)[:4000]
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
        "model": GROQ_MODEL,
        "messages": messages,
        "stream": True,
        "temperature": 0.3,
        "max_completion_tokens": 1024
    }

    # Stream Groq response

    async def generate():

        timeout = httpx.Timeout(
            connect=15.0,
            read=120.0,
            write=30.0,
            pool=15.0
        )

        try:

            async with httpx.AsyncClient(
                timeout=timeout
            ) as client:

                async with client.stream(
                    "POST",
                    GROQ_URL,
                    headers={
                        "Authorization": f"Bearer {GROQ_API_KEY}",
                        "Content-Type": "application/json"
                    },
                    json=payload
                ) as response:

                    if response.status_code != 200:

                        error_body = await response.aread()
                        print("Groq error:", error_body.decode()[:1000])

                        yield "\nAI Error: Groq request failed. Check your API key, model and account limits."
                        return

                    async for line in response.aiter_lines():

                        if not line.startswith("data:"):
                            continue

                        data_text = line[5:].strip()

                        if data_text == "[DONE]":
                            break

                        try:
                            data = json.loads(data_text)

                            content = (
                                data.get("choices", [{}])[0]
                                .get("delta", {})
                                .get("content", "")
                            )

                            if content:
                                yield content

                        except (json.JSONDecodeError, IndexError, KeyError):
                            continue

        except httpx.TimeoutException:
            yield "\nError: AI response timed out."

        except httpx.HTTPError as error:
            print("Groq connection error:", str(error))
            yield "\nError: Could not connect to Groq."

        except Exception as error:
            print("Unexpected AI error:", str(error))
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
# LOCAL FRONTEND
# =====================================

if FRONTEND_DIR.is_dir():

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
