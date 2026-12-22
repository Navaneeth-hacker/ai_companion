"""
actions/terminal_runner.py — Execute shell commands in the terminal for Mark-LVII.

Auto-discovered by core/action_loader.py via the module-level TOOL dict.
Follows AGENTS.md rules:
  - Never creates or touches Qt widgets directly (uses thread-safe player methods).
  - Parks destructive or privileged commands behind core/confirm.py's HUD gate.
  - Reports honest outcomes via core/outcome.py.
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

from core import confirm, outcome

_MAX_MODEL_OUTPUT = 3500
_MAX_HUD_OUTPUT = 16000
_DEFAULT_TIMEOUT = 30
_MAX_TIMEOUT = 120

_DANGEROUS_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?:^|[;&|\s])sudo\b", re.IGNORECASE), "runs with elevated privileges (sudo)"),
    (re.compile(r"\brm\s+[^\n]*(?:-[^\s]*r[^\s]*f|-[^\s]*f[^\s]*r|--recursive)", re.IGNORECASE), "recursively force-deletes files"),
    (re.compile(r"\b(?:mkfs(?:\.\w+)?|fdisk|parted|wipefs)\b", re.IGNORECASE), "modifies or formats a disk/filesystem"),
    (re.compile(r"\bdd\s+[^\n]*\bof=/dev/", re.IGNORECASE), "writes directly to a block device"),
    (re.compile(r">\s*/dev/(?:sd|nvme|vd|hd|loop)", re.IGNORECASE), "redirects output to a device node"),
    (re.compile(r"\b(?:shutdown|reboot|poweroff|halt)\b", re.IGNORECASE), "changes machine power state"),
    (re.compile(r"(?:curl|wget)\b[^\n|]*\|\s*(?:ba|z|da)?sh\b", re.IGNORECASE), "pipes remote script directly into a shell"),
    (re.compile(r"\b(?:chmod|chown)\s+[^\n]*-R\b", re.IGNORECASE), "recursively changes permissions or ownership"),
    (re.compile(r"\bsystemctl\s+(?:stop|disable|mask)\b", re.IGNORECASE), "stops or disables a system service"),
)

_WORKDIR_ALIASES = {
    "home": Path.home(),
    "desktop": Path.home() / "Desktop",
    "downloads": Path.home() / "Downloads",
    "documents": Path.home() / "Documents",
    "mark-lvii": Path(__file__).resolve().parent.parent,
    "jarvis": Path(__file__).resolve().parent.parent,
}


def _resolve_cwd(raw_cwd: Optional[str]) -> Path:
    if not raw_cwd or not str(raw_cwd).strip():
        return Path.home()
    cleaned = str(raw_cwd).strip()
    alias = _WORKDIR_ALIASES.get(cleaned.lower())
    if alias is not None and alias.is_dir():
        return alias
    candidate = Path(cleaned).expanduser().resolve()
    if not candidate.is_dir():
        raise FileNotFoundError(f"Working directory does not exist: {candidate}")
    return candidate


def _danger_reason(command: str) -> Optional[str]:
    for pattern, reason in _DANGEROUS_PATTERNS:
        if pattern.search(command):
            return reason
    return None


def _clamp_timeout(raw_timeout) -> int:
    if raw_timeout is None or raw_timeout == "":
        return _DEFAULT_TIMEOUT
    try:
        val = int(raw_timeout)
    except (TypeError, ValueError):
        return _DEFAULT_TIMEOUT
    return max(1, min(val, _MAX_TIMEOUT))


def _format_combined_output(stdout: str, stderr: str, limit: int) -> str:
    parts = []
    if stdout and stdout.strip():
        parts.append(stdout.rstrip())
    if stderr and stderr.strip():
        parts.append(f"[stderr]\n{stderr.rstrip()}")
    combined = "\n".join(parts) if parts else "(no output)"
    if len(combined) > limit:
        combined = combined[:limit] + "\n... [truncated]"
    return combined


def _execute_command(command: str, cwd: Path, timeout: int, player=None) -> str:
    """Run command synchronously via the platform shell and report honest outcome."""
    if sys.platform == "win32":
        shell_cmd = ["cmd.exe", "/c", command]
    else:
        shell_bin = shutil.which("bash") or "/bin/sh"
        shell_cmd = [shell_bin, "-lc", command]

    try:
        proc = subprocess.run(
            shell_cmd,
            cwd=str(cwd),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        out_text = _format_combined_output(
            exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or ""),
            exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or ""),
            _MAX_HUD_OUTPUT,
        )
        if player:
            try:
                player.write_log(f"FRIDAY: Terminal timed out after {timeout}s — {command}")
                player.show_content(f"Terminal Timeout: {command[:50]}", out_text)
            except Exception:
                pass
        return outcome.failed(
            "run_terminal",
            f"command timed out after {timeout} seconds",
            command=command,
            cwd=str(cwd),
            output=out_text[:_MAX_MODEL_OUTPUT],
        )
    except Exception as exc:
        return outcome.failed("run_terminal", str(exc), command=command, cwd=str(cwd))

    hud_output = _format_combined_output(proc.stdout, proc.stderr, _MAX_HUD_OUTPUT)
    model_output = _format_combined_output(proc.stdout, proc.stderr, _MAX_MODEL_OUTPUT)

    if player:
        try:
            player.write_log(f"FRIDAY: Terminal [{proc.returncode}] $ {command}")
            player.show_content(f"Terminal ({proc.returncode}): {command[:50]}", hud_output)
        except Exception:
            pass

    if proc.returncode == 0:
        return outcome.done(
            "run_terminal",
            command=command,
            cwd=str(cwd),
            exit_code=0,
            output=model_output,
        )
    return outcome.failed(
        "run_terminal",
        f"command exited with status {proc.returncode}",
        command=command,
        cwd=str(cwd),
        exit_code=proc.returncode,
        output=model_output,
    )


def _launch_terminal_window(command: str, cwd: Path, player=None) -> str:
    """Open an interactive terminal window running the command."""
    if sys.platform == "win32":
        proc = subprocess.Popen(
            ["cmd.exe", "/c", "start", "cmd.exe", "/k", command],
            cwd=str(cwd),
        )
        if player:
            try:
                player.write_log(f"FRIDAY: Launched terminal window for: {command}")
            except Exception:
                pass
        return outcome.unverified(
            "run_terminal",
            "launched interactive Windows terminal window",
            command=command,
            cwd=str(cwd),
            pid=proc.pid,
        )

    if sys.platform == "darwin":
        escaped = command.replace("\\", "\\\\").replace('"', '\\"')
        script = f'tell application "Terminal" to do script "cd \\"{cwd}\\" && {escaped}"'
        proc = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, check=False)
        if proc.returncode == 0:
            return outcome.done("run_terminal", command=command, cwd=str(cwd), window="Terminal.app")
        return outcome.failed("run_terminal", proc.stderr.strip() or "AppleScript failed", command=command)

    wrapped = f"{command}; exec bash"
    candidates = [
        ("ptyxis", ["ptyxis", "--new-window", "--", "bash", "-lc", wrapped]),
        ("gnome-terminal", ["gnome-terminal", "--", "bash", "-lc", wrapped]),
        ("konsole", ["konsole", "-e", "bash", "-lc", wrapped]),
        ("xfce4-terminal", ["xfce4-terminal", "-e", f"bash -lc {shlex.quote(wrapped)}"]),
        ("kitty", ["kitty", "bash", "-lc", wrapped]),
        ("alacritty", ["alacritty", "-e", "bash", "-lc", wrapped]),
        ("xterm", ["xterm", "-e", "bash", "-lc", wrapped]),
    ]
    log_path = Path(__file__).resolve().parent.parent / "reports" / "terminal_window.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    for binary, argv in candidates:
        if shutil.which(binary):
            log_fh = open(log_path, "ab")
            try:
                proc = subprocess.Popen(
                    argv,
                    cwd=str(cwd),
                    stdin=subprocess.DEVNULL,
                    stdout=log_fh,
                    stderr=log_fh,
                    start_new_session=True,
                )
            finally:
                log_fh.close()
            if player:
                try:
                    player.write_log(f"FRIDAY: Opened {binary} for: {command}")
                except Exception:
                    pass
            return outcome.unverified(
                "run_terminal",
                f"requested {binary} window to run command",
                command=command,
                cwd=str(cwd),
                terminal=binary,
                pid=proc.pid,
            )
    return outcome.failed(
        "run_terminal",
        "no supported terminal emulator found (ptyxis, gnome-terminal, konsole, xfce4-terminal, kitty, alacritty, xterm)",
        command=command,
    )


def run_terminal(parameters: dict, player=None, session_memory=None) -> str:
    """Execute a terminal command (capturing output or opening a terminal window)."""
    del session_memory
    command = str(parameters.get("command", "")).strip()
    if not command:
        return outcome.failed("run_terminal", "no command was provided")

    try:
        cwd = _resolve_cwd(parameters.get("cwd"))
    except Exception as exc:
        return outcome.failed("run_terminal", str(exc), command=command)

    timeout = _clamp_timeout(parameters.get("timeout"))
    open_window = bool(parameters.get("open_window", False))

    reason = _danger_reason(command)
    if reason is not None:
        if confirm.pending_title():
            return outcome.ask(
                "run_terminal",
                "another confirmation is already waiting on screen — answer that one first",
                command=command,
            )

        def _confirmed_run() -> str:
            if open_window:
                return _launch_terminal_window(command, cwd, player=player)
            return _execute_command(command, cwd, timeout, player=player)

        return confirm.request(
            key="run_terminal",
            title=f"Run terminal command ({reason})",
            detail=f"Directory: {cwd}\nCommand: {command}",
            run=_confirmed_run,
        )

    if open_window:
        return _launch_terminal_window(command, cwd, player=player)
    return _execute_command(command, cwd, timeout, player=player)


TOOL = {
    "name": "run_terminal",
    "tier": "core",
    "brief": "Run a shell command in the terminal and return its stdout, stderr, and exit code.",
    "description": (
        "Run a command in the system terminal (bash on Linux/macOS, cmd on Windows) "
        "and return its exit code and output. Destructive or privileged commands require "
        "on-screen user confirmation. Set open_window=true to open a visible terminal window."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "command": {
                "type": "STRING",
                "description": "The shell command to execute (e.g. 'ls -la', 'git status', 'ollama list').",
            },
            "cwd": {
                "type": "STRING",
                "description": "Optional working directory path or shortcut (home, desktop, downloads, documents, jarvis).",
            },
            "timeout": {
                "type": "INTEGER",
                "description": "Optional timeout in seconds (1-120, default 30).",
            },
            "open_window": {
                "type": "BOOLEAN",
                "description": "If true, open a visible terminal window instead of capturing output silently.",
            },
        },
        "required": ["command"],
    },
    "handler": run_terminal,
}
