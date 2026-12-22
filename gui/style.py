"""gui/style.py — Futuristic dark glassmorphism design tokens for FRIDAY.

Modern typography, colour blending, rounded glass frames, neon cyan + purple
buttons and slim scrollbars. Stylesheets reference C palette hex strings so
live re-theming updates every widget immediately.
"""
from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF
from PyQt6.QtGui import QColor, QFont, QPolygonF

from gui.theme import C

DISPLAY_FAMILIES = ["Inter", "SF Pro Display", "Segoe UI", "Bahnschrift",
                    "Noto Sans", "Ubuntu", "DejaVu Sans"]
MONO_FAMILIES = ["JetBrains Mono", "Cascadia Mono", "Fira Code", "SF Mono",
                 "Consolas", "Menlo", "DejaVu Sans Mono", "monospace"]
DISPLAY_CSS = ("'Inter', 'SF Pro Display', 'Segoe UI', 'Bahnschrift', "
               "'Noto Sans', 'Ubuntu', 'DejaVu Sans', sans-serif")
MONO_CSS = ("'JetBrains Mono', 'Cascadia Mono', 'Fira Code', 'SF Mono', "
            "'Consolas', 'Menlo', 'DejaVu Sans Mono', monospace")


def _apply_weight(f: QFont, weight) -> None:
    if weight is None:
        return
    try:
        if int(getattr(weight, "value", weight)) < 0:
            return
    except (TypeError, ValueError):
        return
    f.setWeight(weight)


def hud_font(size: float, weight=None, italic: bool = False) -> QFont:
    f = QFont()
    f.setFamilies(DISPLAY_FAMILIES)
    f.setPointSizeF(float(size) + 1.0)
    _apply_weight(f, weight)
    f.setItalic(bool(italic))
    return f


def mono_font(size: float, weight=None) -> QFont:
    f = QFont()
    f.setFamilies(MONO_FAMILIES)
    f.setPointSizeF(float(size))
    _apply_weight(f, weight)
    return f


def px_font(px: float, weight=QFont.Weight.Normal, mono: bool = False,
            spacing: float = 0.0) -> QFont:
    f = QFont()
    f.setFamilies(MONO_FAMILIES if mono else DISPLAY_FAMILIES)
    f.setPixelSize(max(1, int(px)))
    _apply_weight(f, weight)
    if spacing:
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, float(spacing))
    return f


def blend(col, a: float, base=None) -> QColor:
    col, bg = QColor(col), QColor(base if base is not None else C.BG)
    k = max(0.0, min(1.0, float(a)))
    return QColor(int(bg.red() + (col.red() - bg.red()) * k),
                  int(bg.green() + (col.green() - bg.green()) * k),
                  int(bg.blue() + (col.blue() - bg.blue()) * k))


def with_alpha(col, a: float) -> QColor:
    c = QColor(col)
    c.setAlphaF(max(0.0, min(1.0, float(a))))
    return c


def chamfer(r: QRectF, cut: float, corners=("tl", "br")) -> QPolygonF:
    """Kept for compatibility with older widgets."""
    x0, y0, x1, y1 = r.left(), r.top(), r.right(), r.bottom()
    pts = [QPointF(x0 + cut, y0)] if "tl" in corners else [QPointF(x0, y0)]
    pts += ([QPointF(x1 - cut, y0), QPointF(x1, y0 + cut)] if "tr" in corners
            else [QPointF(x1, y0)])
    pts += ([QPointF(x1, y1 - cut), QPointF(x1 - cut, y1)] if "br" in corners
            else [QPointF(x1, y1)])
    pts += ([QPointF(x0 + cut, y1), QPointF(x0, y1 - cut)] if "bl" in corners
            else [QPointF(x0, y1)])
    if "tl" in corners:
        pts.append(QPointF(x0, y0 + cut))
    return QPolygonF(pts)


def btn_css(kind: str = "dim", align: str = "left", radius: int = 8) -> str:
    """Rounded glassmorphism button styles.

    kind: "primary" | "purple" | "on" | "off" | "choice" | "dim" | "danger" | "pill"
    """
    pad = "padding: 0 12px;" if align == "left" else "padding: 0 8px;"
    base = f"text-align: {align}; {pad} border-radius: {radius}px;"
    if kind == "primary":
        return f"""
            QPushButton {{
                background: {C.PRI_GHO}; color: {C.WHITE};
                border: 1px solid {C.PRI_DIM}; {base}
            }}
            QPushButton:hover {{
                background: {C.PANEL_HI}; border-color: {C.PRI}; color: {C.WHITE};
            }}
            QPushButton:disabled {{ color: {C.TEXT_DIM}; border-color: {C.BORDER}; }}"""
    if kind == "purple":
        return f"""
            QPushButton {{
                background: {C.PURPLE_GHO}; color: {C.WHITE};
                border: 1px solid {C.PURPLE_DIM}; {base}
            }}
            QPushButton:hover {{
                background: {C.PANEL_HI}; border-color: {C.PURPLE}; color: {C.WHITE};
            }}
            QPushButton:disabled {{ color: {C.TEXT_DIM}; border-color: {C.BORDER}; }}"""
    if kind == "on":
        return f"""
            QPushButton {{
                background: {C.PANEL2}; color: {C.GREEN};
                border: 1px solid {C.GREEN_D}; {base}
            }}
            QPushButton:hover {{ border-color: {C.GREEN}; color: {C.WHITE}; }}
            QPushButton:disabled {{ color: {C.TEXT_DIM}; border-color: {C.BORDER}; }}"""
    if kind == "danger":
        return f"""
            QPushButton {{
                background: {C.PANEL}; color: {C.RED};
                border: 1px solid {C.BORDER}; {base}
            }}
            QPushButton:hover {{ border-color: {C.RED}; color: {C.WHITE}; }}"""
    if kind == "choice":
        return f"""
            QPushButton {{
                background: {C.PANEL2}; color: {C.PRI};
                border: 1px solid {C.BORDER_A}; {base}
            }}
            QPushButton:hover {{ color: {C.WHITE}; border-color: {C.PRI_DIM}; background: {C.PANEL_HI}; }}"""
    if kind == "pill":
        return f"""
            QPushButton {{
                background: {C.PANEL}; color: {C.TEXT_MED};
                border: 1px solid {C.BORDER}; border-radius: 12px; padding: 2px 10px;
            }}
            QPushButton:hover {{
                color: {C.WHITE}; border-color: {C.PRI_DIM}; background: {C.PANEL_HI};
            }}
            QPushButton:checked {{
                background: {C.PRI_GHO}; color: {C.PRI}; border: 1px solid {C.PRI};
            }}"""
    return f"""
        QPushButton {{
            background: {C.PANEL}; color: {C.TEXT_MED if kind == 'dim' else C.TEXT_DIM};
            border: 1px solid {C.BORDER}; {base}
        }}
        QPushButton:hover {{
            color: {C.WHITE}; border-color: {C.BORDER_B}; background: {C.PANEL_HI};
        }}
        QPushButton:disabled {{ color: {C.TEXT_DIM}; border-color: {C.BORDER}; }}"""


def input_css(radius: int = 10) -> str:
    return f"""
        QLineEdit, QTextEdit {{
            background: {C.PANEL2}; color: {C.WHITE};
            border: 1px solid {C.BORDER}; border-radius: {radius}px;
            padding: 6px 10px; selection-background-color: {C.PRI_GHO};
        }}
        QLineEdit:focus, QTextEdit:focus {{
            border: 1px solid {C.PRI};
        }}"""


def scroll_css() -> str:
    return f"""
        QScrollBar:vertical {{
            background: transparent; width: 6px; border: none; margin: 4px 1px;
        }}
        QScrollBar::handle:vertical {{
            background: {C.BORDER_B}; border-radius: 3px; min-height: 24px;
        }}
        QScrollBar::handle:vertical:hover {{ background: {C.PRI_DIM}; }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; border: none; }}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
        QScrollBar:horizontal {{ height: 0; }}"""
