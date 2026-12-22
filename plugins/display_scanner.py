"""
Drop-in FRIDAY plugin for scanning, reading (OCR), saving, and inspecting the
active device display across Linux (Wayland portal / X11), Windows, and macOS.
"""

from __future__ import annotations

import time
from pathlib import Path

from core import gemini, outcome

PLUGIN = {
    "name": "scan_display",
    "description": (
        "Scans the display of the device FRIDAY is running on. "
        "Supports four modes via 'action': "
        "'scan' (capture the screen and analyze/summarize what is visible), "
        "'ocr' (extract readable text visible on the display), "
        "'save' (capture and save a screenshot PNG to Desktop or a safe path), "
        "'info' (report monitor resolution, display server, open windows, and available capture backends). "
        "Use this whenever the user asks to scan the display, read text on screen, "
        "save a screenshot, or inspect connected monitors/display setup. "
        "For quick inline Live-camera/screen Q&A without saving or full OCR reports, "
        "screen_process may also be used."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "enum": ["scan", "ocr", "save", "info"],
                "description": "scan | ocr | save | info (default: scan)",
            },
            "question": {
                "type": "STRING",
                "description": "Optional question or focus area when action is 'scan'.",
            },
            "save_path": {
                "type": "STRING",
                "description": "Optional filename/path under Desktop, Downloads, or Documents when action is 'save'.",
            },
        },
        "required": [],
    },
    "tier": "core",
    "brief": "Scan, read text from, save, or inspect the device display.",
}

_SAFE_ROOTS = (
    Path.home() / "Desktop",
    Path.home() / "Downloads",
    Path.home() / "Documents",
    Path.home() / "Pictures",
)


def _log(player, text: str) -> None:
    if player:
        try:
            player.write_log(f"FRIDAY: {text}")
        except Exception:
            pass


def _show(player, title: str, text: str) -> None:
    if player:
        try:
            player.show_content(title, text)
        except Exception:
            pass


def _safe_save_path(requested: str) -> Path:
    default = Path.home() / "Desktop" / f"friday_display_{int(time.time())}.png"
    raw = (requested or "").strip()
    if not raw:
        return default
    p = Path(raw).expanduser()
    if not p.is_absolute():
        p = Path.home() / "Desktop" / p
    try:
        resolved = p.resolve()
    except Exception:
        return default
    for root in _SAFE_ROOTS:
        try:
            resolved.relative_to(root.resolve())
            resolved.parent.mkdir(parents=True, exist_ok=True)
            return resolved
        except ValueError:
            continue
    return default


def _analyze_image(img_bytes: bytes, mime_type: str, prompt: str) -> str | None:
    try:
        from google.genai import types
        contents = [
            types.Part.from_bytes(data=img_bytes, mime_type=mime_type),
            prompt,
        ]
        resp = gemini.call(contents, tier=gemini.SMART, timeout_ms=25_000)
        if resp is None:
            return None
        text = getattr(resp, "text", None)
        if text:
            return str(text).strip()
        return None
    except Exception as exc:
        print(f"[DisplayScanner] Gemini vision error: {exc}")
        return None


def _local_ocr_bytes(img_bytes: bytes) -> str | None:
    """Optional local OCR fallback when rapidocr_onnxruntime or pytesseract is installed."""
    try:
        import io
        import numpy as np
        import PIL.Image
        img = PIL.Image.open(io.BytesIO(img_bytes)).convert("RGB")
        try:
            from rapidocr_onnxruntime import RapidOCR
            ocr = RapidOCR()
            rows, _ = ocr(np.asarray(img))
            if rows:
                lines = [str(r[1]).strip() for r in rows if len(r) >= 2 and str(r[1]).strip()]
                if lines:
                    return "\n".join(lines)
        except ImportError:
            pass
        try:
            import pytesseract
            txt = pytesseract.image_to_string(img)
            if txt and txt.strip():
                return txt.strip()
        except ImportError:
            pass
    except Exception as exc:
        print(f"[DisplayScanner] Local OCR unavailable: {exc}")
    return None


def _format_display_info(info: dict) -> str:
    lines = [
        f"OS: {info.get('os', '?')}",
        f"Session: {info.get('session', '?')}",
        f"Backends: {', '.join(info.get('backends') or []) or 'none'}",
    ]
    monitors = info.get("monitors") or []
    if monitors:
        lines.append("Monitors:")
        for m in monitors:
            if m.get("index", 0) == 0 and len(monitors) > 1:
                continue
            tag = " (primary)" if m.get("primary") else ""
            lines.append(
                f"  - {m.get('output')}: {m.get('width')}x{m.get('height')} "
                f"at ({m.get('left')},{m.get('top')}){tag}"
            )
    windows = info.get("open_windows") or []
    if windows:
        lines.append(f"Open windows ({len(windows)}):")
        for w in windows[:15]:
            lines.append(f"  - {w.get('app') or '?'}: {w.get('title') or ''}")
    return "\n".join(lines)


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Scan, read text from, save, or inspect the device display."""
    params = parameters or {}
    action = str(params.get("action") or "scan").strip().lower()
    question = str(params.get("question") or "").strip()
    save_path = str(params.get("save_path") or "").strip()

    try:
        from actions import screen_processor
    except Exception as exc:
        return f"Display scanner could not load screen capture module: {exc}"

    try:
        if action not in ("scan", "ocr", "save", "info"):
            return "Valid scan_display actions are: scan, ocr, save, info."

        if action == "info":
            info = screen_processor.display_info()
            report = _format_display_info(info)
            _show(player, "DISPLAY INFO", report)
            _log(player, f"Display info collected ({info.get('session')}).")
            return report

        if action == "save":
            raw, _mime = screen_processor._capture_screen_raw()
            target = _safe_save_path(save_path)
            target.write_bytes(raw)
            msg = f"Display captured and saved to {target} ({len(raw):,} bytes)."
            _show(player, "DISPLAY CAPTURED", msg)
            _log(player, msg)
            return msg

        if action == "ocr":
            raw, mime = screen_processor._capture_screen_raw()
            extracted = _local_ocr_bytes(raw)
            if not extracted:
                comp, comp_mime = screen_processor._compress(raw, "PNG" if "png" in mime else "JPEG")
                prompt = (
                    "Transcribe all legible text visible on this display faithfully, "
                    "preserving line breaks and grouping by window or section. "
                    "Do not add commentary."
                )
                extracted = _analyze_image(comp, comp_mime, prompt)
            if not extracted:
                return "Captured the display, but could not extract text (vision/OCR unavailable)."
            _show(player, "DISPLAY OCR", extracted[:12000])
            _log(player, f"Display OCR complete ({len(extracted)} chars).")
            return outcome.untrusted("screen", extracted[:6000])

        # Default: scan / analyze
        comp, comp_mime = screen_processor._capture_screen()
        prompt = (
            "You are FRIDAY analyzing a live capture of the user's computer display. "
            "Report concisely: (1) active app/window, (2) key visible content or text, "
            "(3) any errors, warnings, or notable UI state."
        )
        if question:
            prompt += f"\nFocus specifically on this request: {question}"
        analysis = _analyze_image(comp, comp_mime, prompt)
        if not analysis:
            info = screen_processor.display_info()
            fallback = _format_display_info(info)
            msg = (
                f"Captured the display ({len(comp):,} bytes), but vision analysis "
                f"could not reach the model.\n\n{fallback}"
            )
            _show(player, "DISPLAY SCAN", msg)
            _log(player, "Display captured; vision analysis unavailable.")
            return msg
        _show(player, "DISPLAY SCAN", analysis[:12000])
        _log(player, "Display scan complete.")
        return outcome.untrusted("screen", analysis[:6000])
    except Exception as exc:
        msg = f"Display {action} failed: {exc}"
        _log(player, msg)
        return msg
