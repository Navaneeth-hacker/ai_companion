"""gui/chat.py — Modern conversational chat UI for FRIDAY.

Features:
  - Glassmorphism chat bubbles (user right, assistant left, system pills)
  - Pure-Python Markdown + fenced code-block syntax highlighting (zero extra deps)
  - Copy message button & Regenerate response button
  - Animated typing indicator
  - Auto-scroll with smart stick-to-bottom behavior
  - Built-in SYS LOG tab so background status lines stay accessible without cluttering chat
  - Full backwards compatibility with LogWidget's `append_log(text)` API
"""
from __future__ import annotations

import html
import re
import time

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QSizePolicy, QStackedWidget, QTextBrowser, QVBoxLayout, QWidget,
)

from gui.style import btn_css, px_font, scroll_css
from gui.theme import C

_CODE_TOKEN_RE = re.compile(
    r"(?P<cmt>#[^\n]*|//[^\n]*)"
    r'|(?P<str>"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')'
    r"|(?P<kw>\b(?:def|class|return|import|from|as|if|elif|else|for|while|try|except|finally|"
    r"with|yield|lambda|and|or|not|in|is|None|True|False|async|await|const|let|var|"
    r"function|export|new|this|struct|impl|fn|pub|match|case|switch|break|continue)\b)"
    r"|(?P<num>\b\d+(?:\.\d+)?\b)"
)


def _highlight_code(raw: str) -> str:
    """Single-pass syntax highlighter that never corrupts generated HTML attributes."""
    out: list[str] = []
    pos = 0
    for m in _CODE_TOKEN_RE.finditer(raw):
        if m.start() > pos:
            out.append(html.escape(raw[pos:m.start()]))
        tok = html.escape(m.group(0))
        kind = m.lastgroup
        if kind == "cmt":
            out.append(f'<span style="color:{C.TEXT_DIM};font-style:italic;">{tok}</span>')
        elif kind == "str":
            out.append(f'<span style="color:{C.GREEN};">{tok}</span>')
        elif kind == "kw":
            out.append(f'<span style="color:{C.PURPLE};font-weight:bold;">{tok}</span>')
        elif kind == "num":
            out.append(f'<span style="color:{C.ACC2};">{tok}</span>')
        else:
            out.append(tok)
        pos = m.end()
    if pos < len(raw):
        out.append(html.escape(raw[pos:]))
    return "".join(out)


def render_markdown_html(text: str) -> str:
    """Convert plain text + lightweight Markdown to clean Qt rich HTML."""
    src = str(text or "")
    parts = re.split(r"```([a-zA-Z0-9_+-]*)\n?(.*?)```", src, flags=re.DOTALL)
    out: list[str] = []
    i = 0
    while i < len(parts):
        chunk = parts[i]
        if chunk:
            lines_html: list[str] = []
            for raw_line in chunk.splitlines():
                line = html.escape(raw_line)
                if line.startswith("### "):
                    lines_html.append(
                        f'<div style="color:{C.PRI};font-weight:700;font-size:13px;margin:4px 0 2px;">'
                        f'{line[4:]}</div>'
                    )
                    continue
                if line.startswith("## "):
                    lines_html.append(
                        f'<div style="color:{C.WHITE};font-weight:700;font-size:14px;margin:5px 0 2px;">'
                        f'{line[3:]}</div>'
                    )
                    continue
                if line.startswith("# "):
                    lines_html.append(
                        f'<div style="color:{C.WHITE};font-weight:700;font-size:15px;margin:6px 0 3px;">'
                        f'{line[2:]}</div>'
                    )
                    continue
                # inline code
                line = re.sub(
                    r"`([^`]+)`",
                    lambda m: (
                        f'<code style="background:{C.BG_DEEP};color:{C.PRI};'
                        f'padding:1px 4px;font-family:monospace;">{m.group(1)}</code>'
                    ),
                    line,
                )
                # bold & italic
                line = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", line)
                line = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<i>\1</i>", line)
                # links
                line = re.sub(
                    r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
                    lambda m: f'<a href="{m.group(2)}" style="color:{C.PRI};text-decoration:none;">{m.group(1)}</a>',
                    line,
                )
                if re.match(r"^\s*[-*]\s+", line):
                    line = re.sub(r"^\s*[-*]\s+", f'<span style="color:{C.PRI};">•</span> ', line)
                lines_html.append(line if line else "<br/>")
            out.append("<br/>".join(lines_html))
        if i + 2 < len(parts):
            lang = parts[i + 1].strip() or "code"
            code = parts[i + 2].strip("\n")
            hl = _highlight_code(code)
            out.append(
                f'<table width="100%" cellspacing="0" cellpadding="6" '
                f'style="background:{C.BG_DEEP};border:1px solid {C.BORDER_B};margin:6px 0;">'
                f'<tr><td style="background:{C.PANEL2};color:{C.TEXT_DIM};font-size:10px;'
                f'border-bottom:1px solid {C.BORDER};padding:3px 8px;">{html.escape(lang.upper())}</td></tr>'
                f'<tr><td style="padding:7px 9px;"><pre style="margin:0;color:{C.WHITE};'
                f'font-family:monospace;font-size:12px;white-space:pre-wrap;">{hl}</pre></td></tr>'
                f'</table>'
            )
        i += 3
    return "".join(out)


class ChatBubble(QWidget):
    """Single glassmorphism message bubble with Copy and optional Regenerate buttons."""

    regenerate_clicked = pyqtSignal(str)

    def __init__(
        self,
        role: str,
        speaker: str,
        text: str,
        ts: str = "",
        prompt_for_regen: str = "",
        parent=None,
    ):
        super().__init__(parent)
        self.role = role  # "user" | "ai" | "err" | "file" | "sys"
        self.speaker = speaker
        self.raw_text = text
        self.ts = ts or time.strftime("%H:%M")
        self._prompt_for_regen = prompt_for_regen

        outer = QHBoxLayout(self)
        outer.setContentsMargins(2, 2, 2, 2)
        outer.setSpacing(0)

        if role == "sys":
            pill = QLabel(f"•  {text}")
            pill.setWordWrap(True)
            pill.setFont(px_font(11))
            pill.setStyleSheet(f"""
                QLabel {{
                    color: {C.TEXT_DIM}; background: {C.PANEL};
                    border: 1px solid {C.BORDER}; border-radius: 10px;
                    padding: 4px 10px;
                }}
            """)
            outer.addStretch(1)
            outer.addWidget(pill, 0)
            outer.addStretch(1)
            return

        card = QFrame()
        card.setObjectName("ChatBubbleCard")
        is_user = role == "user"
        if is_user:
            bg, bd = C.PURPLE_GHO, C.PURPLE_DIM
            hdr_col = C.WHITE
        elif role == "err":
            bg, bd = C.PANEL, C.RED
            hdr_col = C.RED
        elif role == "file":
            bg, bd = C.PANEL2, C.GREEN_D
            hdr_col = C.GREEN
        else:
            bg, bd = C.PANEL2, C.BORDER_B
            hdr_col = C.PRI

        card.setStyleSheet(f"""
            QFrame#ChatBubbleCard {{
                background: {bg};
                border: 1px solid {bd};
                border-radius: 14px;
            }}
        """)
        card.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        card.setMaximumWidth(680)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(4)

        hdr = QHBoxLayout()
        hdr.setSpacing(6)
        who = QLabel(speaker)
        who.setFont(px_font(10, QFont.Weight.Bold, spacing=1.2))
        who.setStyleSheet(f"color: {hdr_col}; background: transparent; border: none;")
        hdr.addWidget(who)

        ts_lbl = QLabel(self.ts)
        ts_lbl.setFont(px_font(10, mono=True))
        ts_lbl.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent; border: none;")
        hdr.addWidget(ts_lbl)
        hdr.addStretch()

        self._copy_btn = QPushButton("Copy")
        self._copy_btn.setFixedHeight(20)
        self._copy_btn.setFont(px_font(9, QFont.Weight.DemiBold))
        self._copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._copy_btn.setStyleSheet(btn_css("dim", align="center", radius=6))
        self._copy_btn.clicked.connect(self._copy)
        hdr.addWidget(self._copy_btn)

        if role == "ai" and self._prompt_for_regen:
            regen = QPushButton("Retry")
            regen.setToolTip("Regenerate response")
            regen.setFixedHeight(20)
            regen.setFont(px_font(9, QFont.Weight.DemiBold))
            regen.setCursor(Qt.CursorShape.PointingHandCursor)
            regen.setStyleSheet(btn_css("choice", align="center", radius=6))
            regen.clicked.connect(lambda: self.regenerate_clicked.emit(self._prompt_for_regen))
            hdr.addWidget(regen)

        lay.addLayout(hdr)

        self._body = QTextBrowser()
        self._body.setOpenExternalLinks(True)
        self._body.setFrameShape(QFrame.Shape.NoFrame)
        self._body.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._body.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._body.setFont(px_font(13))
        self._body.setStyleSheet(f"""
            QTextBrowser {{
                background: transparent;
                color: {C.RED if role == 'err' else C.WHITE if is_user else C.TEXT};
                border: none;
                padding: 0;
                selection-background-color: {C.PRI_GHO};
            }}
        """)
        self._body.setHtml(render_markdown_html(text))
        self._body.document().setDocumentMargin(0)
        lay.addWidget(self._body)

        if is_user:
            outer.addStretch(1)
            outer.addWidget(card, 0)
        else:
            outer.addWidget(card, 0)
            outer.addStretch(1)

        QTimer.singleShot(0, self._fit_height)

    def _fit_height(self) -> None:
        try:
            doc = self._body.document()
            doc.setTextWidth(max(180, min(620, self.parentWidget().width() - 96 if self.parentWidget() else 420)))
            h = int(doc.size().height()) + 6
            self._body.setFixedHeight(max(22, h))
            self._body.setMinimumWidth(min(620, max(90, int(doc.idealWidth()) + 8)))
        except Exception:
            pass

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit_height()

    def _copy(self) -> None:
        cb = QApplication.clipboard()
        if cb:
            cb.setText(self.raw_text)
        self._copy_btn.setText("Copied")
        QTimer.singleShot(1200, lambda: self._copy_btn.setText("Copy"))


class TypingIndicator(QWidget):
    """Animated neon dot indicator while the assistant is thinking."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._dots = 0
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 2, 6, 2)
        self._lbl = QLabel("FRIDAY is thinking")
        self._lbl.setFont(px_font(11, QFont.Weight.DemiBold))
        self._lbl.setStyleSheet(f"""
            QLabel {{
                color: {C.PRI}; background: {C.PANEL2};
                border: 1px solid {C.BORDER_B}; border-radius: 10px;
                padding: 5px 12px;
            }}
        """)
        lay.addWidget(self._lbl)
        lay.addStretch()
        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._tick)
        self.hide()

    def set_active(self, active: bool) -> None:
        if active:
            self.show()
            if not self._tmr.isActive():
                self._tmr.start(320)
        else:
            self._tmr.stop()
            self.hide()

    def _tick(self) -> None:
        self._dots = (self._dots + 1) % 4
        self._lbl.setText("FRIDAY is thinking" + ("." * self._dots))


class ChatPanel(QWidget):
    """Modern chat view with bubbles, Markdown, Copy/Regenerate & SYS LOG toggle.

    Implements the same `append_log(text)` thread-safe contract as `LogWidget`.
    """

    _log_in = pyqtSignal(str)
    regenerate_requested = pyqtSignal(str)
    message_recorded = pyqtSignal(str, str, str)  # (role, text, ts)

    _TAGS = {"sys": "SYS", "err": "ERR", "file": "FILE", "quiz": "QUIZ"}

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ai_name_lc = "friday"
        self._last_user_prompt = ""
        self._silent_replay = False

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        # Compact tab strip
        tabs = QHBoxLayout()
        tabs.setSpacing(6)
        self._btn_chat = QPushButton("CHAT")
        self._btn_sys = QPushButton("ACTIVITY LOG")
        for b in (self._btn_chat, self._btn_sys):
            b.setCheckable(True)
            b.setFixedHeight(22)
            b.setFont(px_font(9.5, QFont.Weight.DemiBold, spacing=1.2))
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(btn_css("pill", align="center"))
        self._btn_chat.setChecked(True)
        self._btn_chat.clicked.connect(lambda: self._switch(0))
        self._btn_sys.clicked.connect(lambda: self._switch(1))
        tabs.addWidget(self._btn_chat)
        tabs.addWidget(self._btn_sys)
        tabs.addStretch()
        self._count_lbl = QLabel("")
        self._count_lbl.setFont(px_font(10, mono=True))
        self._count_lbl.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        tabs.addWidget(self._count_lbl)
        root.addLayout(tabs)

        self._stack = QStackedWidget()
        root.addWidget(self._stack, 1)

        # Page 0: conversational bubbles
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }" + scroll_css())
        self._scroll.viewport().setStyleSheet("background: transparent;")

        self._bubbles_host = QWidget()
        self._bubbles_host.setStyleSheet("background: transparent;")
        self._bubbles_lay = QVBoxLayout(self._bubbles_host)
        self._bubbles_lay.setContentsMargins(4, 4, 6, 4)
        self._bubbles_lay.setSpacing(8)
        self._empty_lbl = QLabel("Start a conversation by typing below or speaking to FRIDAY.")
        self._empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_lbl.setWordWrap(True)
        self._empty_lbl.setFont(px_font(12))
        self._empty_lbl.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent; padding: 20px;")
        self._bubbles_lay.addWidget(self._empty_lbl)
        self._typing = TypingIndicator()
        self._bubbles_lay.addWidget(self._typing)
        self._bubbles_lay.addStretch(1)
        self._scroll.setWidget(self._bubbles_host)
        self._stack.addWidget(self._scroll)

        # Page 1: compact system log browser
        self._sys_view = QTextBrowser()
        self._sys_view.setReadOnly(True)
        self._sys_view.setFrameShape(QFrame.Shape.NoFrame)
        self._sys_view.setFont(px_font(11.5, mono=True))
        self._sys_view.setStyleSheet(f"""
            QTextBrowser {{
                background: {C.BG_DEEP}; color: {C.TEXT_MED};
                border: 1px solid {C.BORDER}; border-radius: 10px;
                padding: 6px 8px;
            }}
        """ + scroll_css())
        self._stack.addWidget(self._sys_view)

        self._msg_count = 0
        self._log_in.connect(self._on_log)

    def _switch(self, idx: int) -> None:
        self._stack.setCurrentIndex(idx)
        self._btn_chat.setChecked(idx == 0)
        self._btn_sys.setChecked(idx == 1)
        if idx == 0:
            self._scroll_bottom()

    def set_thinking(self, active: bool) -> None:
        self._typing.set_active(bool(active))
        if active:
            self._scroll_bottom()

    def append_log(self, text: str) -> None:
        self._log_in.emit(str(text or ""))

    def clear_chat(self) -> None:
        while self._bubbles_lay.count() > 0:
            item = self._bubbles_lay.takeAt(0)
            w = item.widget()
            if w and w not in (self._empty_lbl, self._typing):
                w.deleteLater()
        self._bubbles_lay.addWidget(self._empty_lbl)
        self._bubbles_lay.addWidget(self._typing)
        self._bubbles_lay.addStretch(1)
        self._empty_lbl.show()
        self._typing.set_active(False)
        self._msg_count = 0
        self._last_user_prompt = ""
        self._count_lbl.setText("")

    def load_messages(self, messages: list[dict]) -> None:
        self.clear_chat()
        self._silent_replay = True
        try:
            for m in messages:
                role = m.get("role", "ai")
                text = m.get("text", "")
                ts = m.get("ts", "")
                if not text:
                    continue
                speaker = "YOU" if role == "user" else "FRIDAY" if role == "ai" else role.upper()
                if role == "user":
                    self._last_user_prompt = text
                self._add_bubble(role, speaker, text, ts, prompt_for_regen=self._last_user_prompt if role == "ai" else "")
        finally:
            self._silent_replay = False
        self._scroll_bottom()

    def _split(self, text: str) -> tuple[str, str, str]:
        head, sep, rest = text.partition(":")
        tl = text.lower()
        if tl.startswith("you:"):
            return "user", "YOU", rest.strip()
        if sep and (tl.startswith(f"{self._ai_name_lc}:") or tl.startswith("friday:") or tl.startswith("jarvis:")):
            return "ai", head.strip().upper(), rest.strip()
        key = head.strip().lower()
        if sep and key in self._TAGS:
            tag = key if key in ("err", "file") else "sys"
            return tag, self._TAGS[key], rest.strip()
        return ("err" if "err" in tl else "sys"), "SYS", text.strip()

    def _on_log(self, raw: str) -> None:
        ts = time.strftime("%H:%M")
        ts_full = time.strftime("%H:%M:%S")
        role, speaker, body = self._split(raw)
        if not body:
            return

        # Always keep raw record in Activity Log
        col = C.RED if role == "err" else C.GREEN if role == "file" else C.PRI if role == "ai" else C.WHITE if role == "user" else C.TEXT_DIM
        self._sys_view.append(
            f'<span style="color:{C.TEXT_DIM};">{ts_full}</span> '
            f'<span style="color:{col};font-weight:bold;">[{html.escape(speaker)}]</span> '
            f'<span style="color:{C.TEXT_MED};">{html.escape(body)}</span>'
        )

        # Keep chat pane clean: show user, ai, err, and file bubbles
        if role in ("user", "ai", "err", "file"):
            if role == "user":
                self._last_user_prompt = body
                self.set_thinking(True)
            elif role == "ai":
                self.set_thinking(False)
            self._add_bubble(
                role,
                speaker,
                body,
                ts,
                prompt_for_regen=self._last_user_prompt if role == "ai" else "",
            )
            if not self._silent_replay and role in ("user", "ai"):
                self.message_recorded.emit(role, body, ts)

    def _add_bubble(self, role: str, speaker: str, text: str, ts: str, prompt_for_regen: str = "") -> None:
        self._empty_lbl.hide()
        bubble = ChatBubble(role, speaker, text, ts=ts, prompt_for_regen=prompt_for_regen)
        bubble.regenerate_clicked.connect(self.regenerate_requested.emit)
        # Insert just before typing indicator & stretch
        insert_idx = max(0, self._bubbles_lay.count() - 2)
        self._bubbles_lay.insertWidget(insert_idx, bubble)
        self._msg_count += 1
        self._count_lbl.setText(f"{self._msg_count} msg")
        # Cap DOM count for performance on long sessions
        if self._bubbles_lay.count() > 260:
            old = self._bubbles_lay.takeAt(0)
            if old and old.widget() and old.widget() not in (self._empty_lbl, self._typing):
                old.widget().deleteLater()
        self._scroll_bottom()

    def _scroll_bottom(self) -> None:
        def _do():
            bar = self._scroll.verticalScrollBar()
            if bar:
                bar.setValue(bar.maximum())
        QTimer.singleShot(25, _do)
        QTimer.singleShot(90, _do)
