"""
Screen & webcam capture for FRIDAY vision.

Provides the capture entry points main.py and plugins use — `_capture_screen()`,
`_capture_screen_raw()`, `_capture_camera()`, `display_info()`, and
`capture_backends()` — plus their helpers (compression, Wayland portal capture,
blank-frame detection, camera auto-detection, config access).
"""
from __future__ import annotations

import io
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

import numpy as np

from core.lazyimport import LazyModule, installed
from memory.config_manager import load_api_keys, update_config

# OpenCV is 224 ms and is only ever touched by the webcam path — see
# core/lazyimport.py. Screen capture never reaches it.
_CV2 = installed("cv2")
cv2 = LazyModule("cv2")

try:
    import mss
    import mss.tools
    _MSS = True
except ImportError:
    _MSS = False

try:
    import PIL.Image
    _PIL = True
except ImportError:
    _PIL = False


def _load_config() -> dict:
    try:
        return load_api_keys()
    except Exception:
        return {}


def _save_config_key(key: str, value) -> None:
    try:
        update_config(**{key: value})
    except Exception as e:
        print(f"[Vision] Could not save config key '{key}': {e}")


def _get_os() -> str:
    return str(_load_config().get("os_system") or platform.system()).lower()


def _session_type() -> str:
    if platform.system() != "Linux":
        return platform.system().lower()
    sess = (os.environ.get("XDG_SESSION_TYPE") or "").strip().lower()
    if sess in ("wayland", "x11"):
        return sess
    if os.environ.get("WAYLAND_DISPLAY"):
        return "wayland"
    if os.environ.get("DISPLAY"):
        return "x11"
    return "headless"


def _is_wayland() -> bool:
    return _session_type() == "wayland"


_IMG_MAX_W = 1280
_IMG_MAX_H = 720
_JPEG_Q    = 82


def _compress(img_bytes: bytes, source_format: str = "PNG") -> tuple[bytes, str]:
    if not _PIL:
        return img_bytes, f"image/{source_format.lower()}"

    try:
        img = PIL.Image.open(io.BytesIO(img_bytes)).convert("RGB")
        img.thumbnail((_IMG_MAX_W, _IMG_MAX_H), PIL.Image.BILINEAR)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=_JPEG_Q, optimize=False)
        return buf.getvalue(), "image/jpeg"
    except Exception as e:
        print(f"[Vision] Image compress failed: {e}")
        return img_bytes, f"image/{source_format.lower()}"


def _is_blank_frame(img_bytes: bytes) -> bool:
    """Return True if the image is completely black/empty (e.g. XWayland mss grab)."""
    if not img_bytes:
        return True
    try:
        if _PIL:
            img = PIL.Image.open(io.BytesIO(img_bytes)).convert("L")
            arr = np.asarray(img, dtype=np.uint8)
            return bool(arr.size == 0 or (int(arr.max()) <= 1 and float(arr.mean()) < 0.2))
    except Exception:
        pass
    return False


def _capture_via_mss() -> bytes:
    if not _MSS:
        raise RuntimeError("mss is not installed.")
    factory = getattr(mss, "MSS", None) or mss.mss
    with factory() as sct:
        monitors = sct.monitors          # [0] = all combined, [1..n] = real screens
        target   = monitors[1] if len(monitors) > 1 else monitors[0]
        shot     = sct.grab(target)
        png      = mss.tools.to_png(shot.rgb, shot.size)
    if _is_blank_frame(png):
        raise RuntimeError("mss returned a blank frame (Wayland blocks X11 screen capture).")
    return png


def _capture_via_portal(timeout_s: int = 30) -> bytes:
    """Capture the display through the sanctioned xdg-desktop-portal Screenshot API.

    Uses Gio with a thread-local GLib.MainContext so it is safe to call from
    worker threads without interfering with Qt's main loop.
    """
    from gi.repository import GLib, Gio

    token = f"friday_{uuid.uuid4().hex[:12]}"
    ctx = GLib.MainContext.new()
    ctx.push_thread_default()
    loop = GLib.MainLoop.new(ctx, False)
    outcome: dict = {}
    sub_id = None
    timeout_id = None

    try:
        conn = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        unique_name = conn.get_unique_name()
        if not unique_name:
            raise RuntimeError("No D-Bus unique name for session bus.")
        sender = unique_name.lstrip(":").replace(".", "_")
        req_path = f"/org/freedesktop/portal/desktop/request/{sender}/{token}"

        def _on_response(_conn, _sender, _path, _iface, _signal, params, _user_data=None):
            try:
                code, results = params.unpack()
                outcome["code"] = int(code)
                outcome["results"] = results if isinstance(results, dict) else {}
            except Exception as exc:
                outcome["error"] = f"Malformed portal response: {exc}"
            finally:
                if loop.is_running():
                    loop.quit()

        def _on_timeout():
            outcome["error"] = f"Screen capture portal timed out after {timeout_s}s."
            if loop.is_running():
                loop.quit()
            return False

        sub_id = conn.signal_subscribe(
            "org.freedesktop.portal.Desktop",
            "org.freedesktop.portal.Request",
            "Response",
            req_path,
            None,
            Gio.DBusSignalFlags.NONE,
            _on_response,
            None,
        )
        timeout_id = GLib.timeout_add_seconds(timeout_s, _on_timeout)

        options = {
            "handle_token": GLib.Variant("s", token),
            "interactive": GLib.Variant("b", False),
        }
        conn.call_sync(
            "org.freedesktop.portal.Desktop",
            "/org/freedesktop/portal/desktop",
            "org.freedesktop.portal.Screenshot",
            "Screenshot",
            GLib.Variant("(sa{sv})", ("", options)),
            GLib.VariantType("(o)"),
            Gio.DBusCallFlags.NONE,
            10_000,
            None,
        )
        loop.run()
    finally:
        if timeout_id is not None:
            try:
                GLib.source_remove(timeout_id)
            except Exception:
                pass
        if sub_id is not None:
            try:
                conn.signal_unsubscribe(sub_id)
            except Exception:
                pass
        ctx.pop_thread_default()

    if outcome.get("error"):
        raise RuntimeError(outcome["error"])
    code = outcome.get("code", -1)
    if code == 1:
        raise RuntimeError("Screen capture was cancelled by the user.")
    if code != 0:
        raise RuntimeError(f"xdg-desktop-portal Screenshot failed (code {code}).")

    uri = str((outcome.get("results") or {}).get("uri") or "").strip()
    if not uri.startswith("file://"):
        raise RuntimeError("Portal did not return a local screenshot file URI.")
    file_path = Path(urllib.request.url2pathname(urllib.parse.urlparse(uri).path))
    if not file_path.is_file():
        raise RuntimeError(f"Portal screenshot file not found: {file_path}")

    data = file_path.read_bytes()
    # Only delete temp files inside temp/runtime dirs, never user Pictures files.
    try:
        resolved = file_path.resolve()
        tmp_roots = (
            Path(tempfile.gettempdir()).resolve(),
            Path("/run").resolve(),
        )
        if any(root in resolved.parents for root in tmp_roots):
            file_path.unlink(missing_ok=True)
    except Exception:
        pass
    if _is_blank_frame(data):
        raise RuntimeError("Portal returned a blank screenshot.")
    return data


def _capture_via_cli() -> bytes:
    """Try standard Linux screenshot CLI tools into a temp PNG file."""
    with tempfile.NamedTemporaryFile(prefix="friday_cap_", suffix=".png", delete=False) as tf:
        tmp_path = Path(tf.name)
    try:
        commands: list[list[str]] = []
        if _is_wayland():
            if shutil.which("grim"):
                commands.append(["grim", str(tmp_path)])
            if shutil.which("gnome-screenshot"):
                commands.append(["gnome-screenshot", "-f", str(tmp_path)])
            if shutil.which("spectacle"):
                commands.append(["spectacle", "-b", "-n", "-o", str(tmp_path)])
        else:
            if shutil.which("scrot"):
                commands.append(["scrot", "-o", str(tmp_path)])
            if shutil.which("gnome-screenshot"):
                commands.append(["gnome-screenshot", "-f", str(tmp_path)])
            if shutil.which("import"):
                commands.append(["import", "-window", "root", str(tmp_path)])

        errors = []
        for cmd in commands:
            try:
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=15,
                )
                if proc.returncode == 0 and tmp_path.is_file() and tmp_path.stat().st_size > 0:
                    data = tmp_path.read_bytes()
                    if not _is_blank_frame(data):
                        return data
                    errors.append(f"{cmd[0]} returned a blank frame")
                else:
                    detail = (proc.stderr or proc.stdout or "").strip()[:120]
                    errors.append(f"{cmd[0]} exit {proc.returncode}: {detail}")
            except Exception as exc:
                errors.append(f"{cmd[0]}: {exc}")
        raise RuntimeError("; ".join(errors) if errors else "No CLI screenshot tool available.")
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass


def _capture_via_pil() -> bytes:
    if not _PIL:
        raise RuntimeError("Pillow is not installed.")
    import PIL.ImageGrab
    img = PIL.ImageGrab.grab()
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    data = buf.getvalue()
    if _is_blank_frame(data):
        raise RuntimeError("PIL ImageGrab returned a blank frame.")
    return data


def capture_backends() -> list[str]:
    """Return available display capture backends on this machine."""
    out: list[str] = []
    if _is_wayland():
        if installed("gi"):
            out.append("xdg-desktop-portal")
        for tool in ("grim", "gnome-screenshot", "spectacle"):
            if shutil.which(tool):
                out.append(tool)
        if _MSS:
            out.append("mss")
        return out

    if _MSS:
        out.append("mss")
    if _PIL:
        out.append("pil-imagegrab")
    if platform.system() == "Linux":
        for tool in ("scrot", "gnome-screenshot", "import"):
            if shutil.which(tool):
                out.append(tool)
    return out


def display_info() -> dict:
    """Return metadata about the active display(s), session, and capture backends."""
    monitors: list[dict] = []
    if _MSS:
        try:
            factory = getattr(mss, "MSS", None) or mss.mss
            with factory() as sct:
                for idx, mon in enumerate(sct.monitors):
                    monitors.append({
                        "index": idx,
                        "left": int(mon.get("left", 0)),
                        "top": int(mon.get("top", 0)),
                        "width": int(mon.get("width", 0)),
                        "height": int(mon.get("height", 0)),
                        "primary": bool(mon.get("is_primary", idx == 1)),
                        "output": str(mon.get("output") or ("all" if idx == 0 else f"display-{idx}")),
                    })
        except Exception as exc:
            print(f"[Vision] monitor query failed: {exc}")

    windows: list[dict] = []
    try:
        from core.screenview import all_windows
        for app, title in all_windows()[:30]:
            windows.append({"app": app, "title": title})
    except Exception:
        pass

    return {
        "os": platform.system(),
        "session": _session_type(),
        "display_env": os.environ.get("DISPLAY", ""),
        "wayland_display": os.environ.get("WAYLAND_DISPLAY", ""),
        "backends": capture_backends(),
        "monitors": monitors,
        "open_windows": windows,
    }


def _capture_screen_raw() -> tuple[bytes, str]:
    """Capture the current display as full-resolution PNG bytes."""
    errors: list[str] = []

    if _is_wayland():
        # Order: CLI wlroots tool if present -> xdg-desktop-portal (GNOME/KDE) -> mss fallback
        if shutil.which("grim"):
            try:
                return _capture_via_cli(), "image/png"
            except Exception as exc:
                errors.append(f"cli: {exc}")
        if installed("gi"):
            try:
                return _capture_via_portal(), "image/png"
            except Exception as exc:
                errors.append(f"portal: {exc}")
        if shutil.which("gnome-screenshot") or shutil.which("spectacle"):
            try:
                return _capture_via_cli(), "image/png"
            except Exception as exc:
                errors.append(f"cli: {exc}")
        if _MSS:
            try:
                return _capture_via_mss(), "image/png"
            except Exception as exc:
                errors.append(f"mss: {exc}")
        raise RuntimeError("Display capture failed on Wayland: " + " | ".join(errors))

    # X11 / Windows / macOS
    if _MSS:
        try:
            return _capture_via_mss(), "image/png"
        except Exception as exc:
            errors.append(f"mss: {exc}")
    if _PIL:
        try:
            return _capture_via_pil(), "image/png"
        except Exception as exc:
            errors.append(f"pil: {exc}")
    if platform.system() == "Linux":
        try:
            return _capture_via_cli(), "image/png"
        except Exception as exc:
            errors.append(f"cli: {exc}")

    raise RuntimeError(
        "Display capture failed. Install mss/Pillow or a screenshot tool. "
        + " | ".join(errors)
    )


def _capture_screen() -> tuple[bytes, str]:
    """Capture the current display and return compressed JPEG bytes + MIME type."""
    raw, mime = _capture_screen_raw()
    fmt = "PNG" if "png" in mime.lower() else "JPEG"
    return _compress(raw, fmt)


def _cv2_backend() -> int:
    """Return the best OpenCV camera backend for the current OS."""
    if not _CV2:
        return 0
    os_name = _get_os()
    if os_name == "windows":
        return cv2.CAP_DSHOW
    if os_name == "mac":
        return cv2.CAP_AVFOUNDATION
    return cv2.CAP_ANY


def _probe_camera(index: int, backend: int, warmup: int = 5) -> bool:
    if not _CV2:
        return False
    cap = cv2.VideoCapture(index, backend)
    if not cap.isOpened():
        cap.release()
        return False
    for _ in range(warmup):
        cap.read()
    ret, frame = cap.read()
    cap.release()
    if not ret or frame is None:
        return False
    return bool(np.mean(frame) > 8)


def _detect_camera_index() -> int:
    backend = _cv2_backend()
    print("[Vision] Auto-detecting camera...")
    for idx in range(6):
        if _probe_camera(idx, backend):
            print(f"[Vision] Camera found at index {idx}")
            _save_config_key("camera_index", idx)
            return idx
        print(f"[Vision] Camera index {idx}: no usable frame")

    print("[Vision] No camera found — defaulting to index 0")
    _save_config_key("camera_index", 0)
    return 0


def _get_camera_index() -> int:
    cfg = _load_config()
    if "camera_index" in cfg:
        return int(cfg["camera_index"])
    return _detect_camera_index()


def _capture_camera() -> tuple[bytes, str]:
    if not _CV2:
        raise RuntimeError("OpenCV (cv2) is not installed. Run: pip install opencv-python")

    index   = _get_camera_index()
    backend = _cv2_backend()
    cap     = cv2.VideoCapture(index, backend)

    if not cap.isOpened():
        raise RuntimeError(f"Camera index {index} could not be opened.")

    for _ in range(10):
        cap.read()

    ret, frame = cap.read()
    cap.release()

    if not ret or frame is None:
        raise RuntimeError("Camera returned no frame.")

    if _PIL:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img = PIL.Image.fromarray(rgb)
        img.thumbnail((_IMG_MAX_W, _IMG_MAX_H), PIL.Image.BILINEAR)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=_JPEG_Q)
        return buf.getvalue(), "image/jpeg"

    _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, _JPEG_Q])
    return buf.tobytes(), "image/jpeg"
