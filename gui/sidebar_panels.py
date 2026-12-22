"""gui/sidebar_panels.py — Reusable futuristic sidebar components for FRIDAY.

Includes:
  - NotesPanel: local personal notes CRUD (search, add, edit, save, delete)
  - PersonalityPanel: 6 switchable personality modes + mood display + custom prompt
  - ActiveMemoryCard: live preview of stored facts from memory/long_term.json
"""
from __future__ import annotations

import time

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QPushButton, QTextEdit, QVBoxLayout, QWidget,
)

from gui.store import (
    PERSONALITIES, create_note, get_personality_info, load_notes, save_notes,
)
from gui.style import btn_css, input_css, px_font, scroll_css
from gui.theme import C


class NotesPanel(QWidget):
    """Local personal notes manager persisted in memory/notes.json."""

    note_saved = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._notes: list[dict] = load_notes()
        self._current_id: str | None = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(4)
        self._search = QLineEdit()
        self._search.setPlaceholderText("Search notes…")
        self._search.setFixedHeight(26)
        self._search.setFont(px_font(11))
        self._search.setStyleSheet(input_css(8))
        self._search.textChanged.connect(self._refresh_list)
        top.addWidget(self._search, 1)

        add_btn = QPushButton("＋")
        add_btn.setToolTip("New note")
        add_btn.setFixedSize(26, 26)
        add_btn.setFont(px_font(13, QFont.Weight.Bold))
        add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        add_btn.setStyleSheet(btn_css("primary", align="center", radius=8))
        add_btn.clicked.connect(self.new_note)
        top.addWidget(add_btn)
        lay.addLayout(top)

        self._list = QListWidget()
        self._list.setFixedHeight(105)
        self._list.setFont(px_font(11))
        self._list.setStyleSheet(f"""
            QListWidget {{
                background: {C.BG_DEEP}; color: {C.TEXT};
                border: 1px solid {C.BORDER}; border-radius: 8px; padding: 2px;
            }}
            QListWidget::item {{ padding: 4px 6px; border-radius: 5px; }}
            QListWidget::item:selected {{ background: {C.PRI_GHO}; color: {C.WHITE}; }}
            QListWidget::item:hover {{ background: {C.PANEL_HI}; }}
        """ + scroll_css())
        self._list.itemClicked.connect(self._on_pick)
        lay.addWidget(self._list)

        self._title_edit = QLineEdit()
        self._title_edit.setPlaceholderText("Note title…")
        self._title_edit.setFixedHeight(26)
        self._title_edit.setFont(px_font(11.5, QFont.Weight.DemiBold))
        self._title_edit.setStyleSheet(input_css(8))
        lay.addWidget(self._title_edit)

        self._body_edit = QTextEdit()
        self._body_edit.setPlaceholderText("Write personal notes here…")
        self._body_edit.setFont(px_font(11.5))
        self._body_edit.setMinimumHeight(74)
        self._body_edit.setStyleSheet(input_css(8) + scroll_css())
        lay.addWidget(self._body_edit, 1)

        btns = QHBoxLayout()
        btns.setSpacing(6)
        save_btn = QPushButton("Save Note")
        save_btn.setFixedHeight(26)
        save_btn.setFont(px_font(10.5, QFont.Weight.DemiBold))
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.setStyleSheet(btn_css("primary", align="center", radius=8))
        save_btn.clicked.connect(self._save_current)
        btns.addWidget(save_btn, 1)

        del_btn = QPushButton("Delete")
        del_btn.setFixedHeight(26)
        del_btn.setFont(px_font(10.5))
        del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        del_btn.setStyleSheet(btn_css("danger", align="center", radius=8))
        del_btn.clicked.connect(self._delete_current)
        btns.addWidget(del_btn)
        lay.addLayout(btns)

        self._refresh_list()
        if self._notes:
            self._load_into_editor(self._notes[0])

    def new_note(self) -> None:
        note = create_note("New Note", "")
        self._notes.insert(0, note)
        save_notes(self._notes)
        self._refresh_list()
        self._load_into_editor(note)
        self._title_edit.setFocus()
        self._title_edit.selectAll()

    def _refresh_list(self) -> None:
        q = self._search.text().strip().lower()
        self._list.clear()
        for n in self._notes:
            title = n.get("title") or "Untitled"
            body = n.get("body") or ""
            if q and q not in title.lower() and q not in body.lower():
                continue
            stamp = time.strftime("%b %d", time.localtime(n.get("updated_at") or time.time()))
            item = QListWidgetItem(f"{title}  ·  {stamp}")
            item.setData(Qt.ItemDataRole.UserRole, n["id"])
            self._list.addItem(item)
            if n["id"] == self._current_id:
                self._list.setCurrentItem(item)

    def _on_pick(self, item: QListWidgetItem) -> None:
        nid = item.data(Qt.ItemDataRole.UserRole)
        for n in self._notes:
            if n["id"] == nid:
                self._load_into_editor(n)
                break

    def _load_into_editor(self, note: dict) -> None:
        self._current_id = note["id"]
        self._title_edit.setText(note.get("title") or "")
        self._body_edit.setPlainText(note.get("body") or "")

    def _save_current(self) -> None:
        title = self._title_edit.text().strip() or "Untitled Note"
        body = self._body_edit.toPlainText()
        if not self._current_id:
            note = create_note(title, body)
            self._notes.insert(0, note)
            self._current_id = note["id"]
        else:
            found = False
            for n in self._notes:
                if n["id"] == self._current_id:
                    n["title"] = title
                    n["body"] = body
                    n["updated_at"] = time.time()
                    found = True
                    break
            if not found:
                note = create_note(title, body)
                self._notes.insert(0, note)
                self._current_id = note["id"]
        self._notes.sort(key=lambda x: float(x.get("updated_at") or 0), reverse=True)
        save_notes(self._notes)
        self._refresh_list()
        self.note_saved.emit(title)

    def _delete_current(self) -> None:
        if not self._current_id:
            return
        self._notes = [n for n in self._notes if n["id"] != self._current_id]
        save_notes(self._notes)
        self._current_id = None
        self._title_edit.clear()
        self._body_edit.clear()
        self._refresh_list()
        if self._notes:
            self._load_into_editor(self._notes[0])


class PersonalityPanel(QWidget):
    """6-mode personality & mood switcher with editable custom instructions."""

    personality_changed = pyqtSignal(dict)

    def __init__(self, initial_id: str = "friendly", custom_prompt: str = "", parent=None):
        super().__init__(parent)
        self._current_id = initial_id or "friendly"
        self._custom_prompt = custom_prompt or ""
        self._btns: dict[str, QPushButton] = {}

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)

        self._mood_lbl = QLabel("")
        self._mood_lbl.setFont(px_font(10.5, QFont.Weight.DemiBold))
        self._mood_lbl.setStyleSheet(f"color: {C.PURPLE}; background: transparent;")
        lay.addWidget(self._mood_lbl)

        grid = QGridLayout()
        grid.setSpacing(5)
        for i, p in enumerate(PERSONALITIES):
            b = QPushButton(f"{p['icon']}  {p['label']}")
            b.setCheckable(True)
            b.setFixedHeight(26)
            b.setFont(px_font(10, QFont.Weight.DemiBold))
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(btn_css("pill", align="center"))
            b.clicked.connect(lambda _=False, pid=p["id"]: self._select(pid))
            self._btns[p["id"]] = b
            grid.addWidget(b, i // 2, i % 2)
        lay.addLayout(grid)

        self._custom_edit = QLineEdit(self._custom_prompt)
        self._custom_edit.setPlaceholderText("Custom personality prompt…")
        self._custom_edit.setFixedHeight(26)
        self._custom_edit.setFont(px_font(10.5))
        self._custom_edit.setStyleSheet(input_css(8))
        self._custom_edit.editingFinished.connect(self._on_custom_commit)
        lay.addWidget(self._custom_edit)

        self._refresh()

    def current_info(self) -> dict[str, str]:
        return get_personality_info(self._current_id, self._custom_prompt)

    def _select(self, pid: str) -> None:
        self._current_id = pid
        self._refresh()
        self.personality_changed.emit(self.current_info())

    def _on_custom_commit(self) -> None:
        self._custom_prompt = self._custom_edit.text().strip()
        if self._current_id == "custom":
            self.personality_changed.emit(self.current_info())

    def _refresh(self) -> None:
        info = self.current_info()
        self._mood_lbl.setText(f"Mood: {info['mood']}")
        for pid, b in self._btns.items():
            b.setChecked(pid == self._current_id)
        self._custom_edit.setVisible(self._current_id == "custom")


class ActiveMemoryCard(QWidget):
    """Live preview of recent memories from memory/long_term.json."""

    manage_clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        self._list_lbl = QLabel("Loading memories…")
        self._list_lbl.setWordWrap(True)
        self._list_lbl.setFont(px_font(10.5))
        self._list_lbl.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
        lay.addWidget(self._list_lbl)

        btn = QPushButton("Manage Memory")
        btn.setFixedHeight(25)
        btn.setFont(px_font(10, QFont.Weight.DemiBold))
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setStyleSheet(btn_css("purple", align="center", radius=8))
        btn.clicked.connect(self.manage_clicked.emit)
        lay.addWidget(btn)

        self.refresh()
        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self.refresh)
        self._tmr.start(8000)

    def refresh(self) -> None:
        try:
            from memory.memory_manager import load_memory
            mem = load_memory()
            items: list[str] = []
            if isinstance(mem, dict):
                ident = mem.get("identity") or {}
                if isinstance(ident, dict):
                    for k, v in list(ident.items())[:2]:
                        items.append(f"• {k}: {str(v)[:34]}")
                prefs = mem.get("preferences") or {}
                if isinstance(prefs, dict):
                    for k, v in list(prefs.items())[:2]:
                        items.append(f"• {k}: {str(v)[:34]}")
                facts = mem.get("facts") or mem.get("notes") or {}
                if isinstance(facts, dict):
                    for k, v in list(facts.items())[:2]:
                        items.append(f"• {k}: {str(v)[:34]}")
            if items:
                self._list_lbl.setText("\n".join(items[:4]))
            else:
                self._list_lbl.setText("No saved facts yet.\nTalk to FRIDAY to build memory.")
        except Exception:
            self._list_lbl.setText("Memory store ready.")
