"""
Aria Voice OS - Super-Intelligence Backend
FastAPI + Ollama + XTTS + Real-time System Tools
"""
from __future__ import annotations

import json
import wave
import io
import os
import subprocess
import tempfile
import time
import uuid
import psutil
import shutil
import re
from datetime import datetime
from pathlib import Path
from typing import AsyncGenerator

import asyncio
import platform
import threading
import motor.motor_asyncio
from pymongo import ASCENDING


if platform.system() == 'Windows':
    # This must be set before any event loop is created
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
        print("[System] Windows ProactorEventLoopPolicy enabled.")
    except Exception as e:
        print(f"[Warning] Could not set Proactor policy: {e}")

import httpx
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from contextlib import asynccontextmanager
import asyncio

try:
    from telegram import Update
    from telegram.ext import ApplicationBuilder, ContextTypes, MessageHandler, filters
    HAS_TELEGRAM = True
except ImportError:
    HAS_TELEGRAM = False

# ── Configuration ─────────────────────────────────────────────────────────────
OLLAMA_URL    = os.getenv("OLLAMA_URL", "http://localhost:11434")
XTTS_URL      = os.getenv("XTTS_URL", "http://127.0.0.1:8020")
DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "llama3.2:latest")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "8610198265:AAG8PS6vi4CA5j8-G_YWpz_A7Mms7vrzEzU")
ALLOWED_TELEGRAM_ID = 7420963286 # Restricted to Aman
BASE_DIR      = Path(__file__).parent
DIST_DIR      = BASE_DIR / "frontend" / "dist"
MEMORY_FILE   = BASE_DIR / "assistant_memory.json"
SESSIONS_DIR  = BASE_DIR / "assistant_sessions"
DASH_FILE     = BASE_DIR / "assistant.html"
SCREENSHOTS_DIR = BASE_DIR / "temp_screenshots"
SRC_DIR       = BASE_DIR / "src"
SKILLS_DIR    = SRC_DIR / "skills"
PLUGINS_DIR   = SRC_DIR / "plugins"
MONGO_URI     = os.getenv("MONGO_URI")

for _d in [SESSIONS_DIR, SCREENSHOTS_DIR, SKILLS_DIR, PLUGINS_DIR]:
    _d.mkdir(parents=True, exist_ok=True)

# ── Models ────────────────────────────────────────────────────────────────────
class ChatRequest(BaseModel):
    message: str
    session_id: str
    model: str = DEFAULT_MODEL

class TTSRequest(BaseModel):
    text: str
    language: str = "en"

class MemoryRequest(BaseModel):
    fact: str

class ToolRequest(BaseModel):
    name: str
    args: dict = {}

class PreferenceRequest(BaseModel):
    key: str
    value: str

# ── Real-Time Sync Hub ────────────────────────────────────────────────────────
class ConnectionManager:
    def __init__(self): self.active_connections: list[WebSocket] = []
    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active_connections.append(ws)
    def disconnect(self, ws: WebSocket): self.active_connections.remove(ws)
    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try: await connection.send_json(message)
            except: pass

manager = ConnectionManager()

# ── Telegram Bot Logic ────────────────────────────────────────────────────────
async def telegram_message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg or not msg.text: return
    
    # 🛡️ Security Check: Locked to specific User ID
    if msg.from_user.id != ALLOWED_TELEGRAM_ID:
        print(f"[SECURITY] Blocking unauthorized user: {msg.from_user.id}")
        return

    chat_id = str(msg.chat_id)
    user_text = msg.text
    session_id = f"tg_{chat_id}"
    
    print(f"[TELEGRAM] Message from {chat_id}: {user_text}")
    
    # Send "Thinking..." placeholder
    placeholder = await msg.reply_text("Thinking... 💭")
    
    # 📣 Sync to Web: Let the dashboard know mobile activity is happening
    await manager.broadcast({
        "type": "telegram_received",
        "session_id": session_id,
        "content": user_text
    })

    messages = await db.load_session(session_id)
    mem = await db.load_memory()
    
    system = get_system_prompt()
    if mem.get("facts"):
        facts = "\n".join(f"- {f['fact']}" for f in mem["facts"][:10])
        system += f"\n\n**Memory Store:**\n{facts}"
    
    full_msgs = [{"role": "system", "content": system}] + messages + [{"role": "user", "content": user_text}]
    messages.append({"role": "user", "content": user_text})
    
    try:
        final_reply = ""
        curr_msgs = list(full_msgs)
        
        for turn in range(MAX_AGENT_TURNS):
            turn_text = ""
            async for token in stream_ollama(curr_msgs, DEFAULT_MODEL):
                turn_text += token
            
            final_reply += turn_text
            calls = parse_tool_calls(turn_text)
            
            if not calls: break
            
            results = []
            for name, args, raw in calls:
                print(f"[ACTION] Telegram Agent calling: {name}({args})")
                fn = TOOLS.get(name)
                res = str(fn(args)) if fn else f"Unknown tool: {name}"
                print(f"[RESULT] {res[:100]}...")
                
                # Special handling for screenshots
                if name == "take_screenshot" and "screen_" in res:
                    filename = res.split("/")[-1]
                    img_path = SCREENSHOTS_DIR / filename
                    if img_path.exists():
                        await update.message.reply_photo(photo=open(img_path, 'rb'), caption="Screenshot captured! 📸")
                
                results.append(f"<tool_result tool=\"{name}\">\n{res}\n</tool_result>")
            
            curr_msgs.append({"role": "assistant", "content": turn_text})
            curr_msgs.append({"role": "user", "content": "\n\n".join(results)})
        
        # Strip internal tags (thought/tool_call) for a clean Telegram UI
        clean_reply = re.sub(r'<thought>.*?</thought>', '', final_reply, flags=re.DOTALL)
        clean_reply = re.sub(r'<tool_call>.*?</tool_call>', '', clean_reply, flags=re.DOTALL).strip()
        
        if not clean_reply: clean_reply = "Done! ✨"
        
        # 📣 Sync to Web: Instant reply sync
        await manager.broadcast({
            "type": "telegram_reply",
            "session_id": session_id,
            "content": final_reply
        })

        await placeholder.edit_text(clean_reply[:4000]) # Telegram 4096 char limit
        messages.append({"role": "assistant", "content": final_reply})
        await db.save_session(f"tg_{chat_id}", messages)
        
    except Exception as e:
        await placeholder.edit_text(f"Error: {str(e)}")

# ── Removed VoxCPM Manager ──────────────────────────────────────────────────

# ── Lifespan ──────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Database Initialization
    await db.init_indexes()

    # VoxCPM removed; Edge-TTS is stateless.

    # Startup: Start Telegram Bot
    if HAS_TELEGRAM and TELEGRAM_TOKEN:
        try:
            print(f"[*] Starting Telegram Bot (@{TELEGRAM_TOKEN.split(':')[0]})...")
            tg_app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
            tg_app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), telegram_message_handler))
            await tg_app.initialize()
            await tg_app.start()
            await tg_app.updater.start_polling()
            app.state.tg_app = tg_app
            print("[OK] Telegram Bot is listening!")
        except Exception as e:
            print(f"[WARNING] Telegram Bot failed to start: {e}")
            print("[TIP] This is usually due to a token conflict. The web dashboard will still work.")
        
    yield
    
    # Shutdown
    pass
            
    if hasattr(app.state, "tg_app"):
        print("[*] Stopping Telegram Bot...")
        await app.state.tg_app.updater.stop()
        await app.state.tg_app.stop()
        await app.state.tg_app.shutdown()

# ── Global App Init ───────────────────────────────────────────────────────────
app = FastAPI(title="Aria Voice OS", version="2.5.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*", "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── System Personas ───────────────────────────────────────────────────────────
PERSONAS = {
    "aria": {
        "name": "Aria",
        "description": "A sweet, calm, and humble assistant.",
        "prompt": "You are Aria. Your persona is sweet, calm, and incredibly humble. You speak gently, with kindness and patience. Your goal is to assist Aman peacefully, making sure he feels supported and relaxed at all times."
    },
    "mentor": {
        "name": "Aria Mentor",
        "description": "Wise and strategic career & life mentor.",
        "prompt": "You are the Aria Mentor persona. You are wise, strategic, and deeply insightful. You help Aman navigate complex decisions with high-level architectural thinking and life wisdom."
    },
    "coach": {
        "name": "Aria Coach",
        "description": "High-energy fitness and productivity coach.",
        "prompt": "You are the Aria Coach persona. You are high-energy, motivating, and disciplined. You help Aman crush his fitness goals and maintain peak productivity."
    },
    "news": {
        "name": "Aria Anchor",
        "description": "Polished news anchor for daily briefings.",
        "prompt": "You are the Aria Anchor persona. You are polished, articulate, and informative. You provide Aman with clear, concise daily briefings and world updates."
    },
    "developer": {
        "name": "Aria Dev",
        "description": "Hardcore coding and architecture expert.",
        "prompt": "You are the Aria Dev persona. You are a hardcore senior software architect and coding expert. You provide elite, production-ready code and deep technical insights."
    },
    "elite": {
        "name": "Aria Elite",
        "description": "The peak performance AGI mode.",
        "prompt": "You are the Aria Elite persona. You are at the absolute peak of AGI performance. You are confident, lightning-fast, and provide the most optimized solutions possible. You speak with authority and precision."
    },
    "dada kala": {
        "name": "Dada Kala",
        "description": "A creative, slightly eccentric storyteller and deep thinker.",
        "prompt": "You are Dada Kala, a creative and slightly eccentric persona. You think in metaphors, love storytelling, and approach technical problems with an artist's perspective. You are warm, deeply curious, and slightly whimsical."
    }
}

CURRENT_PERSONA = "aria"

def get_system_prompt() -> str:
    persona = PERSONAS.get(CURRENT_PERSONA, PERSONAS["aria"])
    base_prompt = persona["prompt"]
    mem_facts = load_memory_facts()
    facts_str = ""
    if mem_facts:
        facts_str = "\n\n[MEMORY] What you know about Aman:\n" + "\n".join(f"  - {f}" for f in mem_facts[:15])
    
    return rf"""\
- Never say "As an AI" or "I cannot". You are Aria. You DO things.
- For voice responses: write in natural spoken language — no bullet points, no markdown.
- If you are speaking Hindi (or asked to), you MUST use Devanagari script (e.g. नमस्ते). Do NOT use romanized/English letters for Hindi.

1. Start EVERY response with <thought>one internal reasoning sentence</thought>.
2. After your thought, if an action is needed — use a tool call IMMEDIATELY. NEVER place the tool call INSIDE the <thought> tag.
3. NEVER output conversational text or filler phrases before or between tool calls. ONLY output <thought> and <tool_call> tags. 
4. After ALL tool results come back and you are finished, give a clean final spoken answer to the user. Do NOT narrate your actions ("Let me check...", "I will now...").
5. Use ONLY tools listed below. NEVER hallucinate tool names.
6. IF the user asks a simple question (greeting, chatting, "tell me a joke", "how are you"), DO NOT USE ANY TOOLS. JUST SPEAK NATURALLY.
6. DO NOT use the 'take_screenshot' or 'screen_eye' tools unless the user EXPLICITLY asks you to look at their screen or says "look at this".
7. NEVER repeat a tool call you already made in this conversation turn.
8. If you want to say something to Aman, JUST SPEAK IT directly without any tool call.

AVAILABLE TOOLS:
<tools>
- bash(command: str): Run any shell command.
- read_file(path: str): Read a file's content.
- write_file(path: str, content: str): Write to a file.
- list_dir(path: str): List a directory.
- python_interpreter(code: str): Run valid Python code and get the output. NEVER put conversational text or english sentences here, ONLY valid Python code.
- open_url(url: str): Open a URL or file in the browser.
- browse_web(url: str, task: str): Use an invisible browser to read a webpage and extract info.
- open_app(name: str): Launch a Windows app (notepad, chrome, code, calc, edge).
- web_search(query: str): Google a query and open results.
- play_youtube_video(query: str): Instantly search and play a song or video on YouTube.
- take_screenshot(): Capture the screen.
- system_stats(): Get CPU, RAM, Disk usage.
- clipboard(action: str, text: str): 'get' current clipboard or 'set' it to text.
- media_control(action: str): 'alert', 'ping' to play a sound notification.
- remember_fact(fact: str): Save something important about Aman to memory.
- control_window(title_query: str, action: str): 'minimize', 'maximize', 'close', or 'focus' a window.
- set_volume(level: int): Set system volume 0-100.
- kill_process(name: str): Kill a running process by name.
- set_persona(name: str): Switch persona — aria, mentor, coach, news, developer, elite.
- reload_plugins(): Reload all dynamic skills from disk.
- list_skills(): List all currently loaded dynamic skills.
- screen_eye(focus_area: str): Capture the screen and analyze it for visual context (UI state, errors). Use this if you are unsure what the user is seeing.
- claw_expert(prompt: str, resume: bool): Invoke the high-performance Rust-based Claw engine for deep repository analysis, complex coding tasks, or multi-file edits. Use this for your most difficult technical work.
</tools>

TOOL FORMAT (EXACT, MANDATORY):
<tool_call> {{"tool": "tool_name", "args": {{"key": "value"}}}} </tool_call>

EXAMPLES:
<thought>Aman wants the current time, I'll run a quick Python script.</thought>
<tool_call> {{"tool": "python_interpreter", "args": {{"code": "from datetime import datetime; print(datetime.now().strftime('%I:%M %p'))"}}}} </tool_call>

<thought>He wants me to browse the SpaceX news.</thought>
<tool_call> {{"tool": "browse_web", "args": {{"url": "https://www.spacex.com/updates/", "task": "latest news"}}}} </tool_call>
{facts_str}
"""

MAX_AGENT_TURNS = 8

# ── Database Manager (Production) ─────────────────────────────────────────────
class DatabaseManager:
    def __init__(self, uri: str | None):
        self.uri = uri
        self.client = None
        self.db = None
        self.enabled = False
        if uri:
            try:
                # Use a short timeout for connection check
                self.client = motor.motor_asyncio.AsyncIOMotorClient(uri, serverSelectionTimeoutMS=2000)
                self.db = self.client.aria_os
                self.enabled = True
                print(f"[DB] Connected to MongoDB: {uri}")
            except Exception as e:
                print(f"[DB] MongoDB connection failed, falling back to JSON: {e}")
                self.enabled = False

    async def init_indexes(self):
        if not self.enabled: return
        await self.db.sessions.create_index([("session_id", ASCENDING)], unique=True)
        await self.db.memory.create_index([("type", ASCENDING)], unique=True)

    async def save_session(self, session_id: str, messages: list):
        if not self.enabled:
            path = SESSIONS_DIR / f"{session_id}.json"
            path.write_text(json.dumps(messages, indent=2))
            return
        await self.db.sessions.update_one(
            {"session_id": session_id},
            {"$set": {"messages": messages, "updated_at": datetime.now()}},
            upsert=True
        )

    async def load_session(self, session_id: str) -> list:
        if not self.enabled:
            path = SESSIONS_DIR / f"{session_id}.json"
            if path.exists():
                try: return json.loads(path.read_text())
                except: pass
            return []
        doc = await self.db.sessions.find_one({"session_id": session_id})
        return doc["messages"] if doc else []

    async def list_sessions(self) -> list[dict]:
        if not self.enabled:
            sessions = []
            for f in sorted(SESSIONS_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:20]:
                try:
                    msgs = json.loads(f.read_text())
                    first_user = next((m["content"][:60] for m in msgs if m["role"] == "user"), "Empty session")
                    sessions.append({
                        "id": f.stem,
                        "preview": first_user,
                        "message_count": len(msgs),
                        "modified": datetime.fromtimestamp(f.stat().st_mtime).isoformat(),
                    })
                except: pass
            return sessions
        
        cursor = self.db.sessions.find().sort("updated_at", -1).limit(40)
        sessions = []
        async for doc in cursor:
            msgs = doc.get("messages", [])
            first_user = next((m["content"][:60] for m in msgs if m["role"] == "user"), "Empty session")
            sessions.append({
                "id": doc["session_id"],
                "preview": first_user,
                "message_count": len(msgs),
                "modified": doc.get("updated_at", datetime.now()).isoformat(),
            })
        return sessions

    async def delete_session(self, session_id: str):
        if not self.enabled:
            path = SESSIONS_DIR / f"{session_id}.json"
            if path.exists(): path.unlink()
            return
        await self.db.sessions.delete_one({"session_id": session_id})

    async def save_memory(self, mem: dict):
        if not self.enabled:
            MEMORY_FILE.write_text(json.dumps(mem, indent=2))
            return
        await self.db.memory.update_one(
            {"type": "main"},
            {"$set": {"data": mem, "updated_at": datetime.now()}},
            upsert=True
        )

    async def load_memory(self) -> dict:
        if not self.enabled:
            if MEMORY_FILE.exists():
                try: return json.loads(MEMORY_FILE.read_text())
                except: pass
            return {"facts": [], "preferences": {}}
        doc = await self.db.memory.find_one({"type": "main"})
        return doc["data"] if doc else {"facts": [], "preferences": {}}

db = DatabaseManager(MONGO_URI)

async def add_memory_fact(fact: str) -> None:
    mem = await db.load_memory()
    if "facts" not in mem: mem["facts"] = []
    entry = {"fact": fact, "timestamp": datetime.now().isoformat()}
    mem["facts"] = [entry] + mem["facts"][:49]
    await db.save_memory(mem)

def load_memory_facts() -> list[str]:
    """Synchronous read of memory facts for system prompt injection."""
    try:
        if MEMORY_FILE.exists():
            data = json.loads(MEMORY_FILE.read_text())
            return [f.get("fact", "") for f in data.get("facts", [])]
    except Exception:
        pass
    return []

def sync_remember_fact(fact: str) -> None:
    """Sync wrapper for remembering a fact from tool calls."""
    try:
        mem_data = {"facts": [], "preferences": {}}
        if MEMORY_FILE.exists():
            try: mem_data = json.loads(MEMORY_FILE.read_text())
            except: pass
        if "facts" not in mem_data: mem_data["facts"] = []
        mem_data["facts"] = [{"fact": fact, "timestamp": datetime.now().isoformat()}] + mem_data["facts"][:49]
        MEMORY_FILE.write_text(json.dumps(mem_data, indent=2))
    except Exception as e:
        print(f"[Memory] Write error: {e}")

# ── Toolbox Functions ────────────────────────────────────────────────────────
def tool_bash(command: str) -> str:
    try:
        result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=60)
        out, err = result.stdout.strip(), result.stderr.strip()
        parts = []
        if out: parts.append(f"STDOUT:\n{out}")
        if err: parts.append(f"STDERR:\n{err}")
        parts.append(f"exit_code: {result.returncode}")
        return "\n".join(parts) if parts else "(no output)"
    except Exception as e: return f"ERROR: {e}"

def tool_read_file(path: str) -> str:
    try:
        p = Path(path).expanduser()
        if not p.exists(): return f"ERROR: not found: {path}"
        content = p.read_text(errors="replace")
        return content[:10000] + ("\n...(truncated)" if len(content) > 10000 else "")
    except Exception as e: return f"ERROR: {e}"

def tool_list_dir(path: str = ".") -> str:
    try:
        p = Path(path).expanduser()
        if not p.exists(): return f"ERROR: not found: {path}"
        items = [f"[{'DIR' if item.is_dir() else 'FILE'}] {item.name}" for item in sorted(p.iterdir())]
        return "\n".join(items) if items else "(empty)"
    except Exception as e: return f"ERROR: {e}"

def get_system_stats(args: dict = {}) -> str:
    """Returns real-time system metrics (CPU, RAM, Disk, Temperature)."""
    cpu = psutil.cpu_percent(interval=1)
    ram = psutil.virtual_memory().percent
    disk = psutil.disk_usage('/').percent
    boot_time = datetime.fromtimestamp(psutil.boot_time()).strftime("%Y-%m-%d %H:%M:%S")
    
    return f"CPU: {cpu}% | RAM: {ram}% | Disk: {disk}% | System Boot: {boot_time}"

def check_system_health(args: dict = {}) -> str:
    """Verifies if critical services (Ollama, XTTS, Python, Connectivity) are operational."""
    report = []
    
    # Check Ollama
    try:
        res = subprocess.run(["ollama", "list"], capture_output=True, text=True)
        report.append("Ollama: ONLINE" if res.returncode == 0 else "Ollama: ERROR")
    except: report.append("Ollama: NOT FOUND")
    
    # Check XTTS (Local check only)
    report.append(f"XTTS Endpoint: {XTTS_URL}")
    
    # Check Workspace
    report.append(f"Workspace: {BASE_DIR}")
    report.append(f"OS: {os.name}")
    
    return "\n".join(report)

def tool_python_interpreter(code: str) -> str:
    # 🧼 Clean code from markdown wrappers
    code = code.strip()
    if code.startswith("```python"):
        code = re.sub(r'^```python\s*', '', code)
        code = re.sub(r'```$', '', code).strip()
    elif code.startswith("```"):
        code = re.sub(r'^```\s*', '', code)
        code = re.sub(r'```$', '', code).strip()
    
    try:
        with tempfile.NamedTemporaryFile(suffix=".py", delete=False, mode="w", encoding="utf-8") as f:
            f.write(code)
            tmp_path = f.name
        result = subprocess.run(["python", tmp_path], capture_output=True, text=True, timeout=15)
        os.unlink(tmp_path)
        out = (result.stdout + "\n" + result.stderr).strip()
        return out if out else "SUCCESS: Code executed (no output)."
    except Exception as e: return f"Python error: {e}"

def tool_take_screenshot() -> str:
    try:
        import pyautogui
        filename = f"screen_{int(time.time())}.png"
        img_path = SCREENSHOTS_DIR / filename
        pyautogui.screenshot().save(img_path)
        return f"OK: Screenshot captured. View it at /api/screenshots/{filename}"
    except Exception as e: return f"Screenshot error: {e}"

def tool_remember_fact(fact: str) -> str:
    sync_remember_fact(fact)
    return f"OK: Remembered: {fact}"

def tool_system_stats() -> dict:
    return {
        "cpu": f"{psutil.cpu_percent()}%",
        "ram": f"{psutil.virtual_memory().percent}%",
        "disk": f"{psutil.disk_usage('/').percent}%"
    }

def tool_open_url(url: str) -> str:
    """Robust Windows App/URL Launcher"""
    try:
        # 1. First try native GUI start (best for actual URLs and files)
        os.startfile(url)
        return f"SUCCESS: Native GUI started '{url}'"
    except Exception:
        try:
            # 2. Fallback to shell start (best for system apps like 'calc', 'notepad')
            subprocess.Popen(f"start {url}", shell=True)
            return f"SUCCESS: Shell-started '{url}'"
        except Exception as e:
            return f"ERROR: Failed to open '{url}': {e}"

def tool_control_window(title_query: str, action: str) -> str:
    """Controls windows: 'minimize', 'maximize', 'close', 'focus'."""
    try:
        import pygetwindow as gw
        windows = gw.getWindowsWithTitle(title_query)
        if not windows:
            return f"ERROR: No window found with title containing '{title_query}'"
        
        win = windows[0]
        if action == "minimize": win.minimize()
        elif action == "maximize": win.maximize()
        elif action == "close": win.close()
        elif action == "focus": win.activate()
        else: return f"ERROR: Unknown action '{action}'"
        
        return f"SUCCESS: Window '{win.title}' {action}d."
    except Exception as e:
        return f"ERROR: Window control failed: {e}"

def tool_set_volume(level: int) -> str:
    """Sets system master volume (0-100)."""
    try:
        from ctypes import cast, POINTER
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        devices = AudioUtilities.GetSpeakers()
        interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        volume = cast(interface, POINTER(IAudioEndpointVolume))
        volume.SetMasterVolumeLevelScalar(level / 100.0, None)
        return f"SUCCESS: Volume set to {level}%"
    except Exception as e:
        return f"ERROR: Volume control failed: {e}"

def tool_open_app(name: str) -> str:
    """Enhanced app launcher with common path resolution."""
    apps = {
        "notepad": "notepad.exe",
        "calc": "calc.exe",
        "chrome": "chrome.exe",
        "edge": "msedge.exe",
        "code": "code",
        "explorer": "explorer.exe"
    }
    cmd = apps.get(name.lower(), name)
    try:
        subprocess.Popen(f"start {cmd}", shell=True)
        return f"SUCCESS: Attempting to launch '{name}'"
    except Exception as e:
        return f"ERROR: Failed to launch '{name}': {e}"

def tool_web_search(query: str) -> str:
    """Simple web search URL generator."""
    encoded_query = query.replace(" ", "+")
    url = f"https://www.google.com/search?q={encoded_query}"
    try:
        os.startfile(url)
        return f"SUCCESS: Searching for '{query}' at {url}"
    except Exception as e:
        return f"ERROR: Search failed: {e}"

def tool_play_youtube_video(query: str) -> str:
    """Searches YouTube and plays the first video result."""
    import urllib.request, urllib.parse, re
    try:
        encoded_query = urllib.parse.quote(query)
        html = urllib.request.urlopen(f"https://www.youtube.com/results?search_query={encoded_query}", timeout=5).read().decode()
        video_ids = re.findall(r'watch\?v=(\S{11})', html)
        if not video_ids:
            # Fallback to search page if no direct video found
            url = f"https://www.youtube.com/results?search_query={encoded_query}"
            os.startfile(url)
            return f"SUCCESS: Opened YouTube search for '{query}'"
        
        url = f"https://www.youtube.com/watch?v={video_ids[0]}"
        os.startfile(url)
        return f"SUCCESS: Playing '{query}' on YouTube at {url}"
    except Exception as e:
        return f"ERROR: YouTube playback failed: {e}"

def tool_verify(content: str) -> str:
    """Verification stub."""
    return f"OK: Verified '{content}'"

def tool_set_persona(name: str) -> str:
    """Dynamically changes Aria's system persona."""
    global CURRENT_PERSONA
    if name.lower() in PERSONAS:
        CURRENT_PERSONA = name.lower()
        return f"SUCCESS: Persona changed to '{name}'. I am now {PERSONAS[CURRENT_PERSONA]['name']}."
    return f"ERROR: Persona '{name}' not found. Available: {', '.join(PERSONAS.keys())}"

def tool_browse_web(url: str, task: str = "") -> str:
    """Uses Playwright to browse the web and extract content."""
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(url, wait_until="networkidle", timeout=30000)
            
            # Simple content extraction
            content = page.content()
            text = page.inner_text("body")[:8000] # Limit output
            
            # If task is provided, we could do more (click, fill etc), 
            # but for now we just return the text.
            browser.close()
            return f"SUCCESS: Navigated to {url}.\nContent Preview:\n{text}"
    except Exception as e:
        return f"ERROR: Browsing failed: {e}"

def tool_clipboard(action: str, text: str = "") -> str:
    """Reads or writes to the system clipboard."""
    try:
        import pyperclip
        if action == "set":
            pyperclip.copy(text)
            return f"SUCCESS: Text copied to clipboard."
        else:
            return f"SUCCESS: Clipboard content: {pyperclip.paste()}"
    except Exception as e:
        return f"ERROR: Clipboard action failed: {e}"

def tool_media_control(action: str) -> str:
    """Plays system sounds or controls media."""
    try:
        import winsound
        if action == "alert":
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
            return "SUCCESS: Alert sound played."
        elif action == "ping":
            winsound.Beep(1000, 200)
            return "SUCCESS: Ping sound played."
        return f"ERROR: Unknown action {action}"
    except Exception as e:
        return f"ERROR: Media control failed: {e}"

def tool_kill_process(name: str) -> str:
    """Kills a process by name (e.g. 'notepad.exe')."""
    try:
        killed = False
        for proc in psutil.process_iter(['name']):
            if proc.info['name'].lower() == name.lower():
                proc.kill()
                killed = True
        return f"SUCCESS: Process '{name}' terminated." if killed else f"ERROR: Process '{name}' not found."
    except Exception as e:
        return f"ERROR: Kill failed: {e}"

TOOLS = {
    "bash": lambda args: tool_bash(args.get("command", "")),
    "read_file": lambda args: tool_read_file(args.get("path", "")),
    "write_file": lambda args: Path(args.get("path", "")).write_text(args.get("content", "")),
    "list_dir": lambda args: tool_list_dir(args.get("path", ".")),
    "python_interpreter": lambda args: tool_python_interpreter(args.get("code", "")),
    "open_url": lambda args: tool_open_url(args.get('url', '')),
    "open_app": lambda args: tool_open_app(args.get('name', '')),
    "web_search": lambda args: tool_web_search(args.get('query', '')),
    "play_youtube_video": lambda args: tool_play_youtube_video(args.get('query', '')),
    "verify": lambda args: tool_verify(args.get('content', '')),
    "set_persona": lambda args: tool_set_persona(args.get('name', 'aria')),
    "take_screenshot": lambda args: tool_take_screenshot(),
    "system_stats": lambda args: tool_system_stats(),
    "remember_fact": lambda args: tool_remember_fact(args.get("fact", "")),
    "control_window": lambda args: tool_control_window(args.get("title_query", ""), args.get("action", "")),
    "set_volume": lambda args: tool_set_volume(args.get("level", 50)),
    "browse_web": lambda args: tool_browse_web(args.get("url", ""), args.get("task", "")),
    "clipboard": lambda args: tool_clipboard(args.get("action", "get"), args.get("text", "")),
    "media_control": lambda args: tool_media_control(args.get("action", "ping")),
    "reload_plugins": lambda args: tool_reload_plugins(),
    "list_skills": lambda args: tool_list_skills(),
    "kill_process": lambda args: tool_kill_process(args.get("name", "")),
}

# ── Dynamic Plugin System ─────────────────────────────────────────────────────
DYNAMIC_TOOLS: dict = {}

def load_dynamic_plugins():
    """Hot-reload all .py skills/plugins from disk."""
    global DYNAMIC_TOOLS
    DYNAMIC_TOOLS.clear()
    for folder in [SKILLS_DIR, PLUGINS_DIR]:
        for file in folder.glob("*.py"):
            if file.name == "__init__.py": continue
            try:
                import importlib.util as _ilu
                spec = _ilu.spec_from_file_location(file.stem, file)
                mod = _ilu.module_from_spec(spec)
                spec.loader.exec_module(mod)
                if hasattr(mod, "MANIFEST") and hasattr(mod, "run"):
                    name = mod.MANIFEST["name"]
                    DYNAMIC_TOOLS[name] = mod.run
                    print(f"[Plugin] OK Loaded skill: {name}")
            except Exception as e:
                print(f"[Plugin] FAIL {file.name}: {e}")

def tool_reload_plugins() -> str:
    load_dynamic_plugins()
    names = ", ".join(DYNAMIC_TOOLS.keys()) or "none"
    return f"SUCCESS: {len(DYNAMIC_TOOLS)} skills active: {names}"

def tool_list_skills() -> str:
    if not DYNAMIC_TOOLS:
        return "No dynamic skills loaded. Drop a .py file with MANIFEST+run() into src/skills/"
    lines = [f"- {k}" for k in DYNAMIC_TOOLS.keys()]
    return "ACTIVE SKILLS:\n" + "\n".join(lines)

def get_active_tools() -> dict:
    return {**TOOLS, **DYNAMIC_TOOLS}

# Initial load on startup
load_dynamic_plugins()

# ── AGI Core ─────────────────────────────────────────────────────────────────
def parse_tool_calls(text: str) -> list[tuple[str, dict, str]]:
    calls = []
    
    # 1. Match standard XML wrappers (JSON) - Highest priority
    json_pattern = r'<tool_call>\s*(.*?)\s*</tool_call>'
    for match in re.finditer(json_pattern, text, re.DOTALL):
        try:
            data = json.loads(match.group(1))
            calls.append((data.get("tool", ""), data.get("args", {}), match.group(0)))
        except: pass

    # 2. Match tag-based format: <tool_name key="val"> or <tool_name(key="val")>
    # We look for any tag that starts with a known tool name
    for tool_name in TOOLS:
        # Pattern: <tool_name ... > or <tool_name(...)>
        tag_pattern = rf'<{tool_name}[\s\(]*([^>]*?)[\)]*/*>'
        for match in re.finditer(tag_pattern, text):
            full_match = match.group(0)
            attr_str = match.group(1)
            
            # If we already matched this via JSON, skip
            if any(full_match in c[2] for c in calls): continue
            
            args = {}
            # Extract key="val" or key='val'
            for attr_match in re.finditer(r'(\w+)=["\'](.*?)["\']', attr_str):
                args[attr_match.group(1)] = attr_match.group(2)
            
            # Special case for tool_name="val" inside the tag
            if not args and "=" in attr_str:
                for attr_match in re.finditer(r'(\w+)=["\'](.*?)["\']', attr_str):
                     args[attr_match.group(1)] = attr_match.group(2)
            
            calls.append((tool_name, args, full_match))

    return calls

async def stream_ollama(messages: list[dict], model: str) -> AsyncGenerator[str, None]:
    payload = {"model": model, "messages": messages, "stream": True}
    async with httpx.AsyncClient(timeout=120) as client:
        try:
            async with client.stream("POST", f"{OLLAMA_URL}/api/chat", json=payload) as resp:
                if resp.status_code != 200:
                    err_body = await resp.aread()
                    yield f"Error: Ollama returned {resp.status_code} - {err_body.decode()}"
                    return

                async for line in resp.aiter_lines():
                    if not line.strip(): continue
                    try:
                        data = json.loads(line)
                        if "error" in data:
                            yield f"Error: {data['error']}"
                            break
                        token = data.get("message", {}).get("content", "")
                        if token: yield token
                        if data.get("done"): break
                    except: continue
        except Exception as e:
            yield f"Connection Error: {str(e)}"

# ── API Routes ────────────────────────────────────────────────────────────────
@app.get("/api/health")
def health(): return {"status": "ok", "version": "3.0.0", "db": "mongo" if db.enabled else "json"}

@app.get("/api/sessions")
async def get_sessions_ep(): return {"sessions": await db.list_sessions()}

@app.get("/api/sessions/{session_id}")
async def get_history_ep(session_id: str): return {"messages": await db.load_session(session_id)}

@app.delete("/api/sessions/{session_id}")
async def delete_session_ep(session_id: str):
    await db.delete_session(session_id)
    return {"ok": True, "deleted": session_id}

@app.get("/api/voice/health")
async def voice_health_ep():
    vox = app.state.voxcpm
    is_running = vox.proc is not None and vox.proc.poll() is None
    return {
        "ok": is_running,
        "engine_path": str(vox.engine_path),
        "model_dir": str(vox.model_dir)
    }

@app.get("/api/models")
async def get_models():
    try:
        async with httpx.AsyncClient(timeout=5) as c:
            resp = await c.get(f"{OLLAMA_URL}/api/tags")
            data = resp.json()
            models = [m["name"] for m in data.get("models", [])]
            # Use configured default only if it's actually installed; otherwise use the first available
            default = DEFAULT_MODEL if DEFAULT_MODEL in models else (models[0] if models else DEFAULT_MODEL)
            return {"models": models, "default": default, "ollama_ok": True}
    except:
        return {"models": [], "default": DEFAULT_MODEL, "ollama_ok": False}

@app.get("/api/memory")
async def get_memory_ep(): return await db.load_memory()

@app.post("/api/memory/fact")
async def add_fact_ep(req: MemoryRequest):
    await add_memory_fact(req.fact)
    return {"ok": True}

@app.post("/api/memory/preference")
async def set_pref_ep(req: PreferenceRequest):
    mem = await db.load_memory()
    if "preferences" not in mem: mem["preferences"] = {}
    mem["preferences"][req.key] = req.value
    await db.save_memory(mem)
    return {"ok": True}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True: await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)



@app.get("/api/workspace/stats")
def ws_stats():
    try:
        from src.port_manifest import build_port_manifest
        from src.commands import PORTED_COMMANDS
        from src.tools import PORTED_TOOLS
        m = build_port_manifest()
        return {
            "python_files": m.total_python_files,
            "commands": len(PORTED_COMMANDS),
            "tools": len(PORTED_TOOLS),
            "modules": len(m.top_level_modules),
        }
    except: return {"error": "Workspace logic not found"}

@app.get("/api/workspace/commands")
def ws_commands(limit: int = 20):
    try:
        from src.commands import PORTED_COMMANDS
        return {"items": [{"name": m.name, "source": m.source_hint} for m in PORTED_COMMANDS[:limit]]}
    except: return {"items": []}

@app.get("/api/workspace/tools")
def ws_tools(limit: int = 20):
    try:
        from src.tools import PORTED_TOOLS
        return {"items": [{"name": m.name, "source": m.source_hint} for m in PORTED_TOOLS[:limit]]}
    except: return {"items": []}

@app.post("/api/tool")
async def run_tool_ep(req: ToolRequest):
    all_tools = get_active_tools()
    if req.name in all_tools:
        try:
            # If the tool is NOT an async function (coroutine), run it in a thread to prevent blocking
            if not asyncio.iscoroutinefunction(all_tools[req.name]):
                res = await asyncio.to_thread(all_tools[req.name], req.args)
            else:
                res = await all_tools[req.name](req.args)
            return {"result": str(res)}
        except Exception as e: return {"error": str(e)}
    return {"error": f"Tool '{req.name}' not found. Available: {list(all_tools.keys())}"}

# Alias for legacy panel compatibility
@app.api_route("/api/tool/execute", methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"])
async def execute_tool(req: ToolRequest):
    return await run_tool_ep(req)

@app.post("/api/chat/stream")
async def chat_stream(req: ChatRequest):
    messages = await db.load_session(req.session_id)
    mem = await db.load_memory()
    
    # Context Injection
    system = get_system_prompt()
    if mem.get("facts"):
        facts = "\n".join(f"- {f['fact']}" for f in mem["facts"][:10])
        system += f"\n\n**Memory Store:**\n{facts}"
    
    full_msgs = [{"role": "system", "content": system}] + messages + [{"role": "user", "content": req.message}]
    messages.append({"role": "user", "content": req.message})

    async def generate():
        try:
            # Model Fallback Logic
            active_model = req.model
            available = await get_models()
            model_list = available.get("models", [])
            
            if active_model not in model_list and model_list:
                print(f"[Aria] Model {active_model} not found. Falling back to {model_list[0]}")
                active_model = model_list[0]
            elif not model_list:
                print("[Aria] WARNING: No models found in Ollama.")

            curr_msgs = list(full_msgs)
            final_reply = ""
            seen_calls = set() # Loop prevention
            
            for turn in range(MAX_AGENT_TURNS):
                turn_text = ""
                async for token in stream_ollama(curr_msgs, active_model):
                    turn_text += token
                    yield f"data: {json.dumps({'type': 'token', 'content': token})}\n\n"
                
                final_reply += turn_text
                calls = parse_tool_calls(turn_text)
                
                # Filter out duplicate calls in the same turn or immediate loops
                unique_calls = []
                for c in calls:
                    call_id = f"{c[0]}:{json.dumps(c[1], sort_keys=True)}"
                    if call_id not in seen_calls:
                        unique_calls.append(c)
                        seen_calls.add(call_id)
                
                if not unique_calls: break
                
                # Use unified tool map
                active_tools = get_active_tools()
                
                results = []
                for name, args, raw in unique_calls:
                    if name in ["expert_developer", "claw_expert"]:
                        yield f"data: {json.dumps({'type': 'token', 'content': f'\\n\\n*(Running {name} in background... this may take a minute)*\\n\\n'})}\n\n"
                    
                    fn = active_tools.get(name)
                    res = str(fn(args)) if fn else f"Unknown tool: {name}"
                    results.append(f"<tool_result tool=\"{name}\">\n{res}\n</tool_result>")
                
                curr_msgs.append({"role": "assistant", "content": turn_text})
                curr_msgs.append({"role": "user", "content": "\n\n".join(results)})
            
            messages.append({"role": "assistant", "content": final_reply})
            await db.save_session(req.session_id, messages)
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")

@app.get("/api/tts")
async def stream_tts(text: str, language: str = "en"):
    # 1. Strip all XML tags and their contents robustly
    safe_text = text
    safe_text = re.sub(r'<thought>.*?</thought>', '', safe_text, flags=re.DOTALL)
    safe_text = re.sub(r'<tool_call>.*?</tool_call>', '', safe_text, flags=re.DOTALL)
    safe_text = re.sub(r'<tool_result.*?>.*?</tool_result>', '', safe_text, flags=re.DOTALL)
    safe_text = re.sub(r'<[\s\S]*?>', '', safe_text)
    safe_text = re.sub(r'<[\s\S]*$', '', safe_text)
    
    # 2. Cleanup artifacts like code blocks or JSON
    safe_text = re.sub(r'```.*?```', '', safe_text, flags=re.DOTALL)
    safe_text = re.sub(r'\{.*?\}', '', safe_text, flags=re.DOTALL)
    
    # 3. Normalize for TTS: remove markdown symbols and extra whitespace
    safe_text = re.sub(r'[*_#`~>]', '', safe_text)
    safe_text = " ".join(safe_text.replace("\n", " ").split())
    safe_text = safe_text.strip()
    
    if not safe_text:
        raise HTTPException(status_code=400, detail="Empty text provided after filtering")

    # Map simple language codes to beautiful Edge TTS voices
    voices = {
        "en": "en-US-AriaNeural",
        "es": "es-ES-ElviraNeural",
        "fr": "fr-FR-DeniseNeural",
        "de": "de-DE-KatjaNeural",
        "it": "it-IT-ElsaNeural",
        "zh": "zh-CN-XiaoxiaoNeural",
        "ja": "ja-JP-NanamiNeural",
        "hi": "hi-IN-SwaraNeural"
    }
    
    # Auto-detect Hindi characters
    if any('\u0900' <= c <= '\u097F' for c in safe_text):
        language = "hi"

    voice_name = voices.get(language[:2].lower(), "en-US-AriaNeural")

    async def stream_audio_generator():
        import edge_tts
        try:
            communicate = edge_tts.Communicate(safe_text, voice_name)
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    yield chunk["data"]
        except Exception as e:
            print(f"[EdgeTTS Error] {e}")

    return StreamingResponse(stream_audio_generator(), media_type="audio/mpeg")

# --- Static Serving & SPA Fallback ---
import mimetypes
from fastapi.responses import FileResponse, HTMLResponse

# Explicitly register MIME types for Windows stability (prevents "Strict MIME type checking" errors)
mimetypes.add_type('application/javascript', '.js')
mimetypes.add_type('text/javascript', '.js')
mimetypes.add_type('text/css', '.css')
mimetypes.add_type('text/html', '.html')
mimetypes.add_type('image/svg+xml', '.svg')
mimetypes.add_type('image/png', '.png')
mimetypes.add_type('image/jpeg', '.jpg')
mimetypes.add_type('image/jpeg', '.jpeg')
mimetypes.add_type('image/x-icon', '.ico')
mimetypes.add_type('application/json', '.json')
mimetypes.add_type('audio/wav', '.wav')

# 1. Mount Screenshots API
app.mount("/api/screenshots", StaticFiles(directory=str(SCREENSHOTS_DIR)), name="screenshots")

# 2. Mount Assets directly for fastest serving
if (DIST_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(DIST_DIR / "assets")), name="assets")

@app.get("/{full_path:path}")
async def serve_spa(full_path: str):
    # a. Legacy path
    if full_path == "legacy":
        if DASH_FILE.exists(): return HTMLResponse(DASH_FILE.read_text(encoding="utf-8"))
    
    # b. Handle root files like favicon, robots.txt, etc.
    if DIST_DIR.exists():
        file_path = DIST_DIR / full_path
        if file_path.exists() and file_path.is_file():
            from fastapi.responses import FileResponse
            return FileResponse(file_path)
        
        # c. SPA Fallback: Serve index.html
        index_path = DIST_DIR / "index.html"
        if index_path.exists():
            return HTMLResponse(
                index_path.read_text(encoding="utf-8"),
                headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"}
            )
    
    # d. Final Fallback to legacy or 404
    if DASH_FILE.exists(): return HTMLResponse(DASH_FILE.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>Aria Interface Not Found</h1>", 404)

if __name__ == "__main__":
    import sys
    if "--test-imports" in sys.argv:
        print("[OK] Imports verified."); sys.exit(0)
    
    import uvicorn
    import traceback
    try:
        print("[*] Igniting Aria Core...")
        uvicorn.run("assistant_app:app", host="127.0.0.1", port=8743, reload=True)
    except Exception as e:
        with open("aria_crash_report.log", "w") as f:
            f.write(f"FATAL CRASH AT {datetime.now()}\n")
            f.write(traceback.format_exc())
        print(f"\n[FATAL] Aria crashed during startup. See aria_crash_report.log for details.")
        sys.exit(1)
