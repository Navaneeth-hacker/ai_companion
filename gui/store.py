"""gui/store.py — Local storage for conversations, personal notes, and personalities.

Uses atomic JSON writes under memory/ (git-ignored) so personal chats and notes
never leak into the repository and never corrupt on crash.
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from pathlib import Path

from gui.theme import BASE_DIR

MEMORY_DIR = BASE_DIR / "memory"
CHATS_FILE = MEMORY_DIR / "chats.json"
NOTES_FILE = MEMORY_DIR / "notes.json"

_LOCK = threading.Lock()

PERSONALITIES: list[dict[str, str]] = [
    {
        "id": "friendly",
        "label": "Friendly",
        "mood": "Warm & Supportive",
        "icon": "✦",
        "prompt": "Be warm, approachable, conversational, and encouraging like a trusted companion.",
    },
    {
        "id": "professional",
        "label": "Professional",
        "mood": "Focused & Precise",
        "icon": "◈",
        "prompt": "Be concise, clear, structured, and executive-ready with zero fluff.",
    },
    {
        "id": "study",
        "label": "Study Partner",
        "mood": "Curious & Patient",
        "icon": "◎",
        "prompt": "Explain step by step, use analogies, check understanding, and quiz gently when helpful.",
    },
    {
        "id": "creative",
        "label": "Creative",
        "mood": "Imaginative & Bold",
        "icon": "✧",
        "prompt": "Brainstorm original ideas, explore unexpected angles, and help craft compelling stories or designs.",
    },
    {
        "id": "strategic",
        "label": "Strategic",
        "mood": "Analytical & Sharp",
        "icon": "⬡",
        "prompt": "Think long-term, highlight trade-offs and risks, prioritize ruthlessly, and recommend clear next moves.",
    },
    {
        "id": "custom",
        "label": "Custom",
        "mood": "User-Defined",
        "icon": "⚙",
        "prompt": "",
    },
]


def _atomic_write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def _read_json(path: Path, default):
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return default


# ── Conversations ────────────────────────────────────────────────────────────

def load_chats() -> list[dict]:
    with _LOCK:
        data = _read_json(CHATS_FILE, [])
        return data if isinstance(data, list) else []


def save_chats(chats: list[dict]) -> None:
    with _LOCK:
        _atomic_write(CHATS_FILE, chats[-100:])


def new_chat(title: str = "New Conversation") -> dict:
    return {
        "id": uuid.uuid4().hex[:10],
        "title": title,
        "created_at": time.time(),
        "updated_at": time.time(),
        "messages": [],
    }


# ── Personal Notes ───────────────────────────────────────────────────────────

def load_notes() -> list[dict]:
    with _LOCK:
        data = _read_json(NOTES_FILE, [])
        return data if isinstance(data, list) else []


def save_notes(notes: list[dict]) -> None:
    with _LOCK:
        _atomic_write(NOTES_FILE, notes)


def create_note(title: str, body: str = "") -> dict:
    now = time.time()
    return {
        "id": uuid.uuid4().hex[:10],
        "title": title.strip() or "Untitled Note",
        "body": body,
        "updated_at": now,
    }


# ── Personality helpers ──────────────────────────────────────────────────────

def get_personality_info(pid: str, custom_prompt: str = "") -> dict[str, str]:
    pid = (pid or "friendly").strip().lower()
    for p in PERSONALITIES:
        if p["id"] == pid:
            out = dict(p)
            if pid == "custom" and custom_prompt.strip():
                out["prompt"] = custom_prompt.strip()
            return out
    return dict(PERSONALITIES[0])
