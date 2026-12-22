# FRIDAY — AI Companion

A cross-platform desktop AI companion with real-time voice conversation, a 3D reactor/holographic avatar HUD, vision, background research agents, routines, local or hosted model support, and direct computer control.

Built for **Linux, Windows, and macOS** — powered by the **Gemini Live API** out of the box, with an optional offline/custom **STT → LLM → TTS** pipeline.

---

## Overview

FRIDAY runs as a single desktop application combining a live voice session with a PyQt6 command-center HUD (`APP_PROTOCOL = "FRIDAY"`, `APP_VERSION = "NEURAL CORE"`):

- **Real-time voice & vision**: Stream audio natively through Gemini Live, or swap in your own speech-to-text, LLM, and text-to-speech stack from **⚙ → ENGINE & PROVIDERS**.
- **Background tasks & deep research**: Delegate multi-step research and long-running jobs to checkpointed agents in `agents/` while continuing to talk.
- **Routines & quiet hours**: Schedule opening briefings, check-ins, topic watches, reminders, and recurring tasks through one unified routine engine.
- **System control & plugins**: Launch/close apps, automate the browser, edit files, run gated terminal commands, scan displays with OCR, and manage GitHub Agent Skills.
- **Honest outcomes & real safety gates**: Tools report what they actually observed (`done`, `unverified`, `failed`, `ask`, `started`), irreversible actions wait for a HUD confirmation button, and reversible actions support voice **undo**.

---

## Screenshots

| AI Orb Workspace (`SPEAKING`) | Holographic Avatar & Notes (`LISTENING`) |
| :---: | :---: |
| ![FRIDAY AI Orb Workspace](docs/screenshots/main-orb.png) | ![FRIDAY Holographic Avatar and Notes](docs/screenshots/face-hud.png) |

| 3D Reactor Core & Tasks (`THINKING`) | Live Theme Customization (Electric Purple) |
| :---: | :---: |
| ![FRIDAY 3D Reactor Core](docs/screenshots/reactor-core.png) | ![FRIDAY Theme Customizer](docs/screenshots/customize-theme.png) |

---

## Capabilities

| Area | Features |
|---|---|
| **Voice & Conversation** | Gemini Live streaming, push-to-talk (**Ctrl+Space**), optional local wake word (`openwakeword`), self-echo guard, sliding-window session continuity, hybrid voice + text input |
| **HUD & Visuals** | Dark navy glassmorphism command center (`gui/`) with neon cyan & purple accents, live CPU/RAM/GPU/network gauges, network sparkline, animated **AI Orb** (with orbiting particles & voice-reactive rings), holographic avatar with viseme lip-sync, 3D reactor core (`ORB` / `FACE` / `CORE` switcher), live theme accent presets, and in-HUD video playback |
| **Chat Workspace** | Modern rounded chat bubbles, Markdown & code syntax highlighting, Copy & Retry/Regenerate buttons, animated typing indicator, auto-scroll, `CHAT` / `ACTIVITY LOG` toggle, local conversation history (`memory/chats.json`), and file/image attachment bar |
| **Sidebars & Personalities** | Left sidebar with companion profile, New Conversation (`Ctrl+N`), Chat History, Personal Notes (`memory/notes.json`), Tasks & Routines, Memory & Settings; right sidebar with AI Status, 6-mode Personality switcher (`Friendly`, `Professional`, `Study Partner`, `Creative`, `Strategic`, `Custom`), Active Memory preview, Telemetry, Voice Controls, and Quick Actions |
| **Alternative Engines** | Optional `providers/` stack: **Whisper** (`faster-whisper` on CPU or API), any **OpenAI-compatible `/v1/chat/completions` endpoint** (Ollama, LM Studio, llama.cpp, vLLM, OpenAI, Groq, DeepSeek, Mistral, xAI, OpenRouter), and **Piper** / **System TTS** / **ElevenLabs** |
| **Background Tasks** | Checkpointed step-by-step execution, resume after restart, time/step budgets, pause on quota exhaustion, voice steering/cancellation, and Markdown reports written to `reports/` |
| **Deep Research** | Structured `PLAN → INVESTIGATE → REVIEW → WRITE → VERIFY` workflow (`agents/researcher.md`) with quotes checked directly against saved page text in code |
| **Routines & Quiet Hours** | One-time, weekly, monthly, interval, startup, and idle-time triggers to speak, run instructions, or launch background tasks; quiet hours pause unprompted alerts while allowing exact-time reminders |
| **Memory & Recall** | Local persistent store (`memory/long_term.json`) with a budgeted prompt core, full-store on-demand search, session summaries, and a Memory panel to view or delete stored facts |
| **Safety & Undo** | HUD-issued confirmation tokens for shutdown, restart, WiFi toggle, and destructive/privileged terminal commands; undo stack for files and settings; untrusted-content markers for web pages and documents |
| **Remote Phone Dashboard** | FastAPI + uvicorn phone control paired via QR code, PBKDF2-hashed pairing key, login rate limiting, expiring tokens, session revocation, HTTP by default on LAN (optional HTTPS via `dashboard_https`) |
| **Platform Awareness** | Detects X11 vs Wayland and macOS permissions at startup and reports limitations clearly instead of pretending unsupported clicks or captures succeeded |

---

## Quick Start

```bash
git clone https://github.com/Navaneeth-hacker/ai_companion.git
cd ai_companion
python setup.py
python main.py
```

`setup.py` checks your Python version, installs only the packages in [requirements.txt](requirements.txt) that match your operating system, and installs Playwright browsers (`chromium` and `firefox`) for browser automation.

On first launch, a setup overlay lets you enter your Gemini API key (saved to `config/api_keys.json`). If you prefer a local-only setup, configure **⚙ → ENGINE & PROVIDERS** instead — no Gemini key is required.

You can also install dependencies manually:

```bash
pip install -r requirements.txt
python -m playwright install chromium firefox
```

---

## Requirements

| Requirement | Details |
|---|---|
| **OS** | Linux, Windows 10/11, or macOS |
| **Python** | 3.11, 3.12, or 3.13 |
| **Microphone & Speakers** | Required for voice interaction (selectable by name in **⚙ → AUDIO DEVICES** with a live test meter) |
| **GPU** | Not required. The avatar, reactor core, HUD video, `faster-whisper`, and `piper-tts` all run on CPU |
| **API Key** | Gemini API key for Gemini Live mode (`config/api_keys.json`). Not needed when using local providers only |
| **Linux Display Server** | Full input/capture support on **X11**. On **Wayland**, OS security restricts synthetic input, window raising, and arbitrary screen capture; FRIDAY reports this at startup while voice, files, web, terminal, and app launching continue normally |
| **macOS Permissions** | Grant **Accessibility** and **Screen Recording** under System Settings → Privacy & Security for typing, clicking, and screen capture |

### Linux Native Tools (optional, for OS actions)

- **Volume**: `pulseaudio-utils` (`pactl`)
- **Brightness**: `brightnessctl` (falls back to `xrandr` on X11)
- **Reminders**: `systemd-run` or `at`
- **URLs**: `xdg-utils` (`xdg-open`)
- **Media playback control**: `playerctl`

### Optional Python Extras

Not installed by default to keep initial setup fast:

- **Wake word**: `openwakeword` (one-click install from **⚙ → WAKE WORD**)
- **Local STT**: `faster-whisper` (one-click from **⚙ → ENGINE & PROVIDERS**)
- **Local neural TTS**: `piper-tts` (one-click from **⚙ → ENGINE & PROVIDERS**)
- **Document/media extras**: `pandas`, `pydub` (plus `ffmpeg` on `PATH`)

---

## Configuration

Copy or inspect [config/api_keys.example.json](config/api_keys.example.json):

```json
{
    "os_system": "linux",
    "local_only": false,
    "gemini_api_key": "",
    "voice_name": "Charon",
    "assistant_name": "FRIDAY",
    "user_name": "",
    "ui_color": "#00d4ff",
    "hud_style": "face",
    "providers": {}
}
```

- `config/api_keys.json` is created on first run and is git-ignored.
- Settings are managed through `memory/config_manager.py` (never edit it from plugins or actions directly).
- `assistant_name` is fixed to `FRIDAY` (`FIXED_ASSISTANT_NAME`).
- Set `"dashboard_https": true` in `config/api_keys.json` to enable self-signed HTTPS + AES-256-GCM encryption for the phone dashboard.

---

## Bundled Actions (`actions/`)

All bundled tools are auto-discovered by `core/action_loader.py`:

| File | Tool / Role | Description |
|---|---|---|
| `background_monitor.py` | Background engine | Watches user-configured topics daily for new headlines |
| `background_tasks.py` | `background_tasks` | Start, inspect, steer, finish early, or cancel background agent tasks |
| `browser_control.py` | `browser_control` | Open URLs, manage tabs, and automate browsers via Playwright |
| `code_helper.py` | `code_helper` | Write, debug, and explain small code snippets |
| `computer_control.py` | `computer_control` | Keyboard shortcuts, mouse input, scrolling, and window actions |
| `computer_settings.py` | `computer_settings` | Volume, mute, brightness, dark mode, WiFi, media keys, and power controls |
| `desktop.py` | `desktop_control` | Desktop and taskbar operations |
| `dev_agent.py` | `dev_agent` | Multi-file coding agent (follows `AGENTS.md`) |
| `file_controller.py` | `file_controller` | Create, read, move, rename, copy, delete, and organize files with undo support |
| `file_processor.py` | `file_processor` | Parse and summarize PDF, DOCX, PPTX, and text documents |
| `flight_finder.py` | `flight_finder` | Search and compare flight options |
| `game_updater.py` | `game_updater` | Update or launch games through supported launchers |
| `open_app.py` | `open_app` | Launch or raise already-running apps and close apps by name safely |
| `proactive.py` | Background engine | Context- and time-aware check-in prompts |
| `reminder.py` | `reminder` | OS-native scheduled notifications and spoken reminders |
| `routines.py` | `routines` | Create, list, toggle, run, remove routines, and manage quiet hours |
| `screen_processor.py` | Vision module | Screen and webcam capture for live vision Q&A |
| `send_message.py` | `send_message` | Send messages through supported messaging apps |
| `system_monitor.py` | Background engine | Continuous CPU, RAM, GPU, and temperature monitoring with alerts |
| `terminal_runner.py` | `run_terminal` | Execute shell commands with HUD output display and confirmation gate for dangerous/privileged commands |
| `video_player.py` | `video_player` | Play local files, direct URLs, or YouTube videos inside the HUD (starts muted, supports seek/pause/mute) |
| `weather_report.py` | `weather_report` | Live weather forecasts |
| `web_search.py` | `web_search` | Multi-mode search (`search`, `news`, `research`, `price`, `compare`) via Gemini grounding + DuckDuckGo fallback |
| `youtube_video.py` | `youtube_video` | Search YouTube videos and fetch/summarize transcripts |

---

## Plugins (`plugins/`)

Plugins are single-file extensions auto-discovered by `core/plugin_loader.py` (files starting with `_` are skipped as helpers/templates):

| File | Plugin | Description |
|---|---|---|
| `display_scanner.py` | `scan_display` | Capture & analyze the screen (`scan`), extract on-screen text (`ocr`), save screenshots (`save`), and inspect monitors/display backends (`info`) across Wayland, X11, Windows, and macOS |
| `github_skills.py` | `github_skills` | Search, inspect, install, list, read, sync, and remove GitHub Agent Skills for Antigravity, Claude, Hermes, and LM Studio |
| `_template.py` | — | Starter template for writing a new plugin |

### Writing a Plugin

Create `plugins/<name>.py` exporting `PLUGIN` and `run()`:

```python
PLUGIN = {
    "name": "my_tool",
    "description": "What the tool does and when to call it.",
    "parameters": {
        "type": "OBJECT",
        "properties": {"query": {"type": "STRING"}},
        "required": ["query"],
    },
}

def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        return "Short spoken reply."
    except Exception as exc:
        return f"Could not complete that: {exc}"
```

Key rules (see [AGENTS.md](AGENTS.md)):
- Never create or modify Qt widgets from `actions/` or `plugins/`; use thread-safe methods on `player` (`write_log`, `show_content`, `show_quiz`, `show_review`, `show_video`).
- Keep `run()` fast and non-raising; offload slow work to a background thread.
- Route LLM calls through `core.gemini` (`gemini.text(...)`, `gemini.as_json(...)`).
- Handle `player is None` cleanly (e.g., tests or remote dashboard calls).

---

## Project Structure

```text
ai_companion/
├── main.py                   # Entry point — live session loop, audio I/O, visemes, tool dispatch
├── ui.py                     # JarvisUI thread-safe facade over gui/
├── setup.py                  # OS-aware installer
├── requirements.txt          # Cross-platform dependencies with sys_platform markers
├── AGENTS.md                 # Rules for coding agents modifying this codebase
├── LICENSE                   # CC BY-NC 4.0 license
├── actions/                  # 24 bundled action and background modules
├── agents/                   # Background agent definitions (Markdown)
│   ├── general.md
│   └── researcher.md
├── config/
│   ├── api_keys.example.json # Template configuration (api_keys.json is git-ignored)
│   └── jarvis.ico            # Application icon
├── core/
│   ├── tasks/                # Background task engine & deep research verifier
│   ├── routines/             # Routine scheduler, rules, lateness & quiet hours
│   ├── action_loader.py      # Auto-discovers actions/
│   ├── plugin_loader.py      # Auto-discovers plugins/ with crash isolation
│   ├── appidentity.py        # Running-app matching & self-process protection
│   ├── audio_devices.py      # Filtered & probed microphone/speaker selector
│   ├── avatar.py             # Holographic head renderer
│   ├── avatar_mesh.py        # Mesh & rig generation
│   ├── face_model.obj        # MediaPipe canonical face mesh (Apache 2.0)
│   ├── viseme.py             # Audio + transcript lip-sync
│   ├── echo.py               # Self-echo guard
│   ├── gemini.py             # Model ladder, deadlines, cooldowns & provider fallback
│   ├── llm_client.py         # Shared LLM client helper
│   ├── outcome.py            # Honest outcome formatting & untrusted-content wrapper
│   ├── confirm.py            # UI-issued confirmation gate
│   ├── undo.py               # Shared undo stack
│   ├── hotkey.py             # Push-to-talk hotkey handler
│   ├── platform_support.py   # Wayland / macOS permission detection
│   ├── lazyimport.py         # Deferred imports for heavy packages
│   ├── prompt.txt            # System prompt template
│   ├── tls.py                # TLS certificate helpers
│   ├── wake_word.py          # Optional local wake word engine
│   └── ...                   # Additional core helpers (stt, tts, screenact, screenview, cloud, installer, code_checks)
├── dashboard/
│   ├── server.py             # FastAPI + uvicorn remote phone dashboard
│   └── static/               # login.html, app.html, crypto-js.min.js
├── gui/
│   ├── window.py             # MainWindow 3-column workspace, sidebars, drawers & content panel
│   ├── hud.py                # Center canvas (AI orb / avatar / reactor / equalizer)
│   ├── orb.py                # Animated neon cyan + purple AI companion orb
│   ├── reactor.py            # 3D software-rendered reactor core
│   ├── chat.py               # Glassmorphism chat bubbles, Markdown, syntax highlight, copy/retry
│   ├── sidebar_panels.py     # Personal notes CRUD, 6-mode personality panel & active memory card
│   ├── store.py              # Local atomic JSON storage for chats, notes & personality presets
│   ├── widgets.py            # Glass panels, gauges, sparkline, task/routine rows & icons
│   ├── overlays.py           # Setup, customize (accent presets + wheel), memory, plugins & audio
│   ├── providers_panel.py    # ENGINE & PROVIDERS configuration panel
│   ├── metrics.py            # System telemetry readers
│   ├── style.py              # Fonts, glassmorphism button/input/scroll styles
│   └── theme.py              # Dark navy + cyan + purple palette & live re-theme engine
├── memory/
│   ├── config_manager.py     # Safe atomic access to config/api_keys.json
│   └── memory_manager.py     # Persistent memory store & recall index
├── plugins/
│   ├── display_scanner.py    # Display capture, OCR & monitor info
│   ├── github_skills.py      # GitHub Agent Skills manager
│   └── _template.py          # Plugin boilerplate
└── providers/                # Optional alternative engine stack
    ├── base.py               # Engine / LLM / STT / TTS contracts
    ├── registry.py           # Lazy provider discovery & construction
    ├── schema.py             # Tool schema conversion & tool budget for small models
    ├── audio.py              # Sample-rate & format conversion
    ├── engine_pipeline.py    # STT -> LLM -> TTS pipeline wearing Live interface
    ├── llm_openai.py         # Any /v1/chat/completions endpoint
    ├── stt_whisper.py        # faster-whisper / transcription API
    ├── tts_piper.py          # Local neural voices (~50 languages)
    ├── tts_system.py         # OS-native TTS (SAPI / say / espeak-ng)
    ├── tts_elevenlabs.py     # ElevenLabs streaming TTS
    └── _tests.py             # Offline tests: python -m providers._tests
```

---

## Testing Providers (Offline)

To run the provider layer checks without network access or API keys:

```bash
python -m providers._tests
```

---

## Data & Privacy

Runtime files and secrets are excluded by [.gitignore](.gitignore):

| Path | Contents |
|---|---|
| `config/api_keys.json` | API keys, user settings, and provider credentials (**plaintext** — never commit) |
| `config/certs/` | Locally generated TLS certificate & key for optional dashboard HTTPS |
| `config/whatsapp_web/` | Linked WhatsApp session data (if used) |
| `memory/long_term.json` | Persistent facts & session summaries |
| `memory/chats.json` | Saved conversation history |
| `memory/notes.json` | Personal notes |
| `memory/routines.json` | Configured routines and quiet hours |
| `memory/tasks/` | Background task checkpoints and saved pages |
| `reports/` | Generated Markdown reports |
| `logs/`, `downloads/`, `screenshots/` | Runtime outputs |

- **Gemini Live mode**: Voice audio and conversation data are sent to Google's Gemini API while the session is active.
- **Local provider mode**: With local STT (`faster-whisper`), a local LLM (e.g., Ollama / LM Studio), and local TTS (`piper-tts` or system voice), audio and transcripts stay on your machine.
- Background web/research agents are isolated from `memory/long_term.json` and block private/loopback URLs (including across redirects).

---

## Third-Party Assets & License

| Asset | Source | License |
|---|---|---|
| `core/face_model.obj` | [MediaPipe](https://github.com/google-ai-edge/mediapipe) canonical face model | Apache License 2.0 |

This repository is based on the MARK open-source assistant project (Copyright © 2026 FatihMakes) and customized as **FRIDAY** (`Navaneeth-hacker/ai_companion`).

Licensed under **[Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0)](https://creativecommons.org/licenses/by-nc/4.0/)** — personal and non-commercial use only. See [LICENSE](LICENSE) for full terms.
