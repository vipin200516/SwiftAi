
const chatBox = document.getElementById("chatBox");
const input = document.getElementById("messageInput");
const sendButton = document.getElementById("sendButton");
const historyBox = document.getElementById("history");

const memoryList = document.getElementById("memoryList");
const memoryInput = document.getElementById("memoryInput");
const addMemoryButton = document.getElementById("addMemory");
const clearMemoryButton = document.getElementById("clearMemory");
const memoryStatus = document.getElementById("memoryStatus");

const exportButton = document.getElementById("exportChat");

const connection = document.getElementById("connection");
const statusDot = document.getElementById("statusDot");
const sidebarStatus = document.getElementById("sidebarStatus");

let messages = [];
let chats = [];
let currentChat = null;
let busy = false;

/* =================================
   CHAT FUNCTIONS
================================= */

function newChat() {
    messages = [];
    currentChat = Date.now();

    chatBox.innerHTML = `
        <div class="welcome" id="welcome">
            <div class="welcome-icon">SwiftAI</div>
            <h1>Welcome to SwiftAI</h1>
            <p>Your personal AI assistant that works offline.</p>
        </div>
    `;

    renderHistory();
}

function addMessage(content, type) {
    const div = document.createElement("div");

    div.className = "message " +
        (type === "user" ? "user-message" : "ai-message");

    const messageText = document.createElement("span");
    messageText.className = "message-text";
    messageText.textContent = content;

    div.appendChild(messageText);
    chatBox.appendChild(div);

    chatBox.scrollTop = chatBox.scrollHeight;

    return div;
}

/* =================================
   COPY AI RESPONSE
================================= */

function addCopyButton(messageElement, content) {
    const copyButton = document.createElement("button");

    copyButton.className = "copy-button";
    copyButton.textContent = "Copy";

    copyButton.onclick = async () => {
        try {
            await navigator.clipboard.writeText(content);

            copyButton.textContent = "Copied!";

            setTimeout(() => {
                copyButton.textContent = "Copy";
            }, 1500);

        } catch (error) {
            alert("Could not copy the response.");
        }
    };

    messageElement.appendChild(copyButton);
}

/* =================================
   CHAT HISTORY
================================= */

function renderHistory() {
    historyBox.innerHTML = "";

    chats.forEach(chat => {
        const item = document.createElement("div");
        item.className = "history-item";

        const openButton = document.createElement("button");

        openButton.className = "history-open";
        openButton.textContent = chat.title || "New conversation";
        openButton.title = chat.title || "New conversation";

        openButton.classList.toggle(
            "active",
            chat.id === currentChat
        );

        openButton.onclick = () => loadChat(chat.id);

        const renameButton = document.createElement("button");

        renameButton.className = "history-rename";
        renameButton.textContent = "✎";
        renameButton.title = "Rename conversation";

        renameButton.onclick = () => renameChat(chat.id);

        const deleteButton = document.createElement("button");

        deleteButton.className = "history-delete";
        deleteButton.textContent = "×";
        deleteButton.title = "Delete conversation";

        deleteButton.onclick = () => deleteChat(chat.id);

        item.appendChild(openButton);
        item.appendChild(renameButton);
        item.appendChild(deleteButton);

        historyBox.appendChild(item);
    });
}

/* =================================
   RENAME CHAT
================================= */

function renameChat(id) {
    const chat = chats.find(c => c.id === id);

    if (!chat) return;

    const newTitle = prompt(
        "Enter a new name for this conversation:",
        chat.title || "New conversation"
    );

    if (newTitle === null) return;

    const trimmedTitle = newTitle.trim();

    if (!trimmedTitle) {
        alert("Chat name cannot be empty.");
        return;
    }

    chat.title = trimmedTitle;

    localStorage.setItem(
        "swiftai_chats",
        JSON.stringify(chats)
    );

    renderHistory();
}

/* =================================
   DELETE CHAT
================================= */

function deleteChat(id) {
    const chat = chats.find(c => c.id === id);

    if (!chat) return;

    if (!confirm("Delete this conversation? This cannot be undone.")) {
        return;
    }

    chats = chats.filter(c => c.id !== id);

    localStorage.setItem(
        "swiftai_chats",
        JSON.stringify(chats)
    );

    if (currentChat === id) {
        newChat();
    } else {
        renderHistory();
    }
}

/* =================================
   SAVE CHAT
================================= */

function saveChat() {
    let chat = chats.find(c => c.id === currentChat);

    if (!chat) {
        chat = {
            id: currentChat,
            title: messages[0]?.content.slice(0, 35) || "New conversation",
            messages: []
        };

        chats.unshift(chat);
    }

    chat.messages = [...messages];

    localStorage.setItem(
        "swiftai_chats",
        JSON.stringify(chats)
    );

    renderHistory();
}

/* =================================
   LOAD CHAT
================================= */

function loadChat(id) {
    const chat = chats.find(c => c.id === id);

    if (!chat || busy) return;

    currentChat = id;
    messages = [...chat.messages];

    chatBox.innerHTML = "";

    messages.forEach(message => {
        const element = addMessage(
            message.content,
            message.role
        );

        if (message.role === "assistant") {
            addCopyButton(element, message.content);
        }
    });

    renderHistory();
}

/* =================================
   EXPORT CHAT
================================= */

function exportChat() {
    if (!messages.length) {
        alert("There is no conversation to export yet.");
        return;
    }

    const chatText = messages.map(message => {
        const role = message.role === "user"
            ? "You"
            : "SwiftAI";

        return role + ":\n" + message.content;

    }).join("\n\n------------------------------\n\n");

    const file = new Blob(
        [
            "SwiftAI Conversation\n",
            "Exported: " + new Date().toLocaleString(),
            "\n\n",
            chatText
        ],
        {
            type: "text/plain;charset=utf-8"
        }
    );

    const url = URL.createObjectURL(file);
    const link = document.createElement("a");

    link.href = url;

    link.download = "SwiftAI_Conversation_" +
        new Date().toISOString().slice(0, 10) + ".txt";

    document.body.appendChild(link);
    link.click();
    link.remove();

    URL.revokeObjectURL(url);
}

/* =================================
   AUTOMATIC ONLINE/OFFLINE DETECTION
================================= */

async function checkConnection() {
    try {
        const response = await fetch("/api/status", {
            cache: "no-store"
        });

        if (!response.ok) {
            throw new Error("Status check failed.");
        }

        const data = await response.json();

        const internetAvailable = data.internet_available;
        const ollamaConnected = data.ollama === "connected";
        const modelInstalled = data.model_installed;

        if (!ollamaConnected) {
            updateConnection(
                "AI unavailable - Ollama disconnected",
                "AI unavailable",
                "#ef4444"
            );

            return;
        }

        if (!modelInstalled) {
            updateConnection(
                "AI unavailable - Model not installed",
                "Model missing",
                "#ef4444"
            );

            return;
        }

        if (internetAvailable) {
            updateConnection(
                "Internet connected | Local AI ready",
                "Online | Local AI Ready",
                "#34d399"
            );

        } else {
            updateConnection(
                "No internet | Local AI ready",
                "Offline | Local AI Ready",
                "#f59e0b"
            );
        }

    } catch (error) {
        updateConnection(
            "Cannot connect to backend",
            "Backend disconnected",
            "#ef4444"
        );
    }
}

function updateConnection(headerText, sidebarText, color) {
    if (connection) {
        connection.textContent = headerText;
        connection.style.color = color;
    }

    if (sidebarStatus) {
        sidebarStatus.textContent = sidebarText;
    }

    if (statusDot) {
        statusDot.style.backgroundColor = color;
        statusDot.style.boxShadow = `0 0 8px ${color}`;
    }
}

/* =================================
   SEND CHAT MESSAGE
================================= */

async function sendMessage() {
    const text = input.value.trim();

    if (!text || busy) return;

    busy = true;
    sendButton.disabled = true;

    const welcome = document.getElementById("welcome");

    if (welcome) welcome.remove();

    addMessage(text, "user");

    messages.push({
        role: "user",
        content: text
    });

    input.value = "";
    input.style.height = "auto";

    const aiElement = addMessage("Thinking...", "assistant");

    let answer = "";

    try {
        const response = await fetch("/api/chat", {
            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                messages: messages.slice(-8)
            })
        });

        if (!response.ok) {
            throw new Error("Backend connection failed.");
        }

        if (!response.body) {
            throw new Error("Streaming is not supported.");
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();

        aiElement.querySelector(".message-text").textContent = "";

        while (true) {
            const { value, done } = await reader.read();

            if (done) break;

            answer += decoder.decode(value, {
                stream: true
            });

            aiElement.querySelector(".message-text").textContent = answer;

            chatBox.scrollTop = chatBox.scrollHeight;
        }

        answer += decoder.decode();

        if (!answer.trim()) {
            answer = "The AI returned an empty response.";
        }

        aiElement.querySelector(".message-text").textContent = answer;

        addCopyButton(aiElement, answer);

        messages.push({
            role: "assistant",
            content: answer
        });

        saveChat();

    } catch (error) {
        aiElement.querySelector(".message-text").textContent =
            "Sorry, I couldn't connect to the AI server. " +
            error.message;

        messages.pop();

    } finally {
        busy = false;
        sendButton.disabled = false;
        input.focus();

        checkConnection();
    }
}

/* =================================
   MEMORY DASHBOARD
================================= */

async function loadMemories() {
    memoryList.textContent = "Loading memories...";

    try {
        const response = await fetch("/api/memory");

        if (!response.ok) {
            throw new Error("Could not load memories.");
        }

        const data = await response.json();

        renderMemories(data.memory || []);

    } catch (error) {
        memoryList.textContent = "Unable to load memories.";
        memoryStatus.textContent = error.message;
    }
}

function renderMemories(memories) {
    memoryList.innerHTML = "";

    if (!memories.length) {
        memoryList.textContent = "No saved memories yet.";
        return;
    }

    memories.forEach(information => {
        const item = document.createElement("div");
        item.className = "memory-item";

        const text = document.createElement("span");
        text.textContent = information;

        const deleteButton = document.createElement("button");

        deleteButton.className = "delete-memory";
        deleteButton.textContent = "X";
        deleteButton.title = "Delete memory";

        deleteButton.onclick = () => deleteMemory(information);

        item.appendChild(text);
        item.appendChild(deleteButton);

        memoryList.appendChild(item);
    });
}

async function addMemory() {
    const information = memoryInput.value.trim();

    if (!information) {
        memoryStatus.textContent = "Enter something to remember.";
        return;
    }

    addMemoryButton.disabled = true;

    try {
        const response = await fetch("/api/memory", {
            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                information: information
            })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Could not save memory.");
        }

        memoryInput.value = "";

        memoryStatus.textContent = data.success
            ? "Memory saved successfully."
            : "This memory already exists.";

        renderMemories(data.memory || []);

    } catch (error) {
        memoryStatus.textContent = error.message;

    } finally {
        addMemoryButton.disabled = false;
    }
}

async function deleteMemory(information) {
    if (!confirm("Are you sure you want to delete this memory?")) {
        return;
    }

    try {
        const response = await fetch(
            "/api/memory/item?information=" +
            encodeURIComponent(information),

            {
                method: "DELETE"
            }
        );

        const data = await response.json();

        if (!response.ok) {
            throw new Error("Could not delete memory.");
        }

        memoryStatus.textContent = data.success
            ? "Memory deleted."
            : "Memory not found.";

        renderMemories(data.memory || []);

    } catch (error) {
        memoryStatus.textContent = error.message;
    }
}

async function clearAllMemories() {
    if (!confirm("Delete ALL saved memories? This cannot be undone.")) {
        return;
    }

    try {
        const response = await fetch("/api/memory", {
            method: "DELETE"
        });

        if (!response.ok) {
            throw new Error("Could not clear memories.");
        }

        memoryList.textContent = "No saved memories yet.";
        memoryStatus.textContent = "All memories cleared.";

    } catch (error) {
        memoryStatus.textContent = error.message;
    }
}

/* =================================
   EVENT LISTENERS
================================= */

document.getElementById("newChat").onclick = newChat;

sendButton.onclick = sendMessage;

addMemoryButton.onclick = addMemory;

clearMemoryButton.onclick = clearAllMemories;

exportButton.onclick = exportChat;

memoryInput.addEventListener("keydown", event => {
    if (event.key === "Enter") {
        addMemory();
    }
});

input.addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        sendMessage();
    }
});

input.addEventListener("input", () => {
    input.style.height = "auto";

    input.style.height =
        Math.min(input.scrollHeight, 120) + "px";
});

document.querySelectorAll(".suggestions button").forEach(button => {
    button.onclick = () => {
        input.value = button.dataset.prompt;
        sendMessage();
    };
});

/* =================================
   INITIALIZE
================================= */

try {
    chats = JSON.parse(
        localStorage.getItem("swiftai_chats") || "[]"
    );

    if (!Array.isArray(chats)) {
        chats = [];
    }

} catch {
    chats = [];
}

renderHistory();

if (chats.length) {
    loadChat(chats[0].id);
} else {
    newChat();
}

loadMemories();

/* Check connection immediately and every 10 seconds */

checkConnection();

setInterval(checkConnection, 10000);
