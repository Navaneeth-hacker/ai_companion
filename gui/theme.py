"""gui/theme.py — Palette, typography and configuration values for FRIDAY's HUD.

Deep black & navy glassmorphism base with neon cyan and electric purple accents.
All hue-linked keys re-theme live through `apply_ui_accent` + `retheme_all_widgets`.
"""
from __future__ import annotations

import json
import math
import os
import platform
import random
import subprocess
import sys
import threading
import time
from pathlib import Path

import psutil

if platform.system() == "Windows":
    _WIN_HIDE: dict = {"creationflags": subprocess.CREATE_NO_WINDOW}
else:
    _WIN_HIDE: dict = {}

# Silence verbose ffmpeg stream banners from Qt Multimedia.
os.environ.setdefault("QT_LOGGING_RULES", "qt.multimedia.*=false")

from PyQt6.QtCore import (
    QEasingCurve, QLineF, QMimeData, QObject, QParallelAnimationGroup, QPointF,
    QPoint, QPropertyAnimation, QRect, QRectF, QSize, QSizeF, Qt, QTimer,
    QUrl, pyqtSignal,
)
from PyQt6.QtGui import (
    QBrush, QColor, QConicalGradient, QDragEnterEvent, QDropEvent, QFont,
    QFontDatabase, QKeySequence, QLinearGradient, QPainter, QPainterPath,
    QPen, QPixmap, QRadialGradient, QShortcut,
)

try:
    from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
    from PyQt6.QtMultimediaWidgets import QGraphicsVideoItem
    HAVE_VIDEO = True
except Exception as _e:            # noqa: BLE001 - reported, never fatal
    QAudioOutput = QMediaPlayer = QGraphicsVideoItem = None
    HAVE_VIDEO = False
    print(f"[Video] playback unavailable ({_e}) — the HUD will not show video.")

from PyQt6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QPushButton, QScrollArea, QSizePolicy, QSplitter,
    QGraphicsScene, QGraphicsView, QGraphicsPixmapItem,
    QStackedWidget, QTextEdit, QVBoxLayout, QWidget, QProgressBar, QSlider,
)

try:
    from core.avatar import HoloAvatar
except Exception:      # pragma: no cover — HUD must never die over cosmetics
    HoloAvatar = None


def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


BASE_DIR   = _base_dir()
CONFIG_DIR = BASE_DIR / "config"
API_FILE   = CONFIG_DIR / "api_keys.json"


def _read_full_config() -> dict:
    """Read api_keys.json config dict. Returns {} on any error."""
    try:
        return json.loads(API_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


APP_VERSION  = "NEURAL CORE"
APP_PROTOCOL = "FRIDAY"

_DEFAULT_W, _DEFAULT_H = 1320, 820
_MIN_W,     _MIN_H     = 940, 620
_LEFT_W  = 236
_RIGHT_W = 286

_OS = platform.system()  # "Windows" | "Darwin" | "Linux"


class C:
    # Deep black & navy glass surfaces
    BG         = "#040714"
    BG_DEEP    = "#02040b"
    PANEL      = "#080f24"
    PANEL2     = "#0c1632"
    PANEL_HI   = "#111f42"
    BORDER     = "#162a4f"
    BORDER_B   = "#254980"
    BORDER_A   = "#1c3766"

    # Neon cyan primary
    PRI        = "#00e5ff"
    PRI_DIM    = "#0097b2"
    PRI_GHO    = "#08293d"

    # Electric purple secondary
    PURPLE     = "#a855f7"
    PURPLE_DIM = "#7e22ce"
    PURPLE_GHO = "#1f1138"

    # Status colours (stay fixed across accent shifts)
    ACC        = "#ff6b2b"
    ACC2       = "#fbbf24"
    GREEN      = "#10f5a0"
    GREEN_D    = "#059669"
    RED        = "#ff4d6d"
    MUTED_C    = "#ff3d71"

    # Typography
    TEXT       = "#d8eeff"
    TEXT_DIM   = "#6b84a8"
    TEXT_MED   = "#94b4d8"
    WHITE      = "#f2f8ff"
    DARK       = "#060b1a"
    BAR_BG     = "#0b142c"


# Keys tied to the primary accent colour — PURPLE and status colours stay balanced
_HUE_LINKED = (
    "BG", "BG_DEEP", "PANEL", "PANEL2", "PANEL_HI",
    "BORDER", "BORDER_B", "BORDER_A",
    "PRI", "PRI_DIM", "PRI_GHO",
    "TEXT", "TEXT_DIM", "TEXT_MED", "WHITE", "DARK", "BAR_BG",
)
_PALETTE_DEFAULTS: dict[str, str] = {k: getattr(C, k) for k in _HUE_LINKED}

DEFAULT_UI_COLOR = _PALETTE_DEFAULTS["PRI"]

ACCENT_PRESETS: list[tuple[str, str]] = [
    ("Neon Cyan",      "#00e5ff"),
    ("Electric Purple","#a855f7"),
    ("Cyber Blue",     "#3b82f6"),
    ("Emerald Pulse",  "#10f5a0"),
    ("Solar Amber",    "#fbbf24"),
    ("Neon Rose",      "#f43f5e"),
]


def apply_ui_accent(accent_hex: str) -> bool:
    """Re-derives the accent-linked palette by hue shift while keeping dark navy depth."""
    import colorsys

    accent_hex = (accent_hex or "").strip().lower()
    if not (accent_hex.startswith("#") and len(accent_hex) == 7):
        return False
    try:
        int(accent_hex[1:], 16)
    except ValueError:
        return False

    def _hsv(h: str) -> tuple[float, float, float]:
        r = int(h[1:3], 16) / 255
        g = int(h[3:5], 16) / 255
        b = int(h[5:7], 16) / 255
        return colorsys.rgb_to_hsv(r, g, b)

    base_h = _hsv(_PALETTE_DEFAULTS["PRI"])[0]
    acc_h, acc_s, _av = _hsv(accent_hex)
    dh = acc_h - base_h
    grey = acc_s < 0.08

    for key, hex0 in _PALETTE_DEFAULTS.items():
        h, s, v = _hsv(hex0)
        if grey:
            s *= 0.15
        # Keep surfaces slightly shifted toward deep navy rather than neon wash
        shift = dh * (0.28 if key in ("BG", "BG_DEEP", "PANEL", "PANEL2", "DARK", "BAR_BG") else 1.0)
        r, g, b = colorsys.hsv_to_rgb((h + shift) % 1.0, s, v)
        setattr(C, key, "#{:02x}{:02x}{:02x}".format(
            int(r * 255 + 0.5), int(g * 255 + 0.5), int(b * 255 + 0.5)))
    return True


def current_palette() -> dict[str, str]:
    return {k: getattr(C, k) for k in _HUE_LINKED}


def retheme_all_widgets(old: dict[str, str], new: dict[str, str]) -> None:
    mapping = {old[k].lower(): new[k].lower()
               for k in old if old[k].lower() != new.get(k, old[k]).lower()}
    if not mapping:
        return
    app = QApplication.instance()
    if app is None:
        return
    for w in app.allWidgets():
        try:
            ss = w.styleSheet()
            if ss:
                s2 = ss
                for o, n in mapping.items():
                    if o in s2:
                        s2 = s2.replace(o, n)
                if s2 != ss:
                    w.setStyleSheet(s2)
            w.update()
        except Exception:
            pass


def qcol(h: str, a: int = 255) -> QColor:
    c = QColor(h)
    c.setAlpha(a)
    return c
