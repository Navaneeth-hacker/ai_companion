"""gui/orb.py — Animated futuristic AI companion orb (software QPainter).

Renders a layered neon cyan + purple glowing orb with rotating tilted rings,
orbiting light particles, and a live audio-reactive halo & pulse ring.
Responds dynamically to AI state: IDLE, LISTENING, THINKING, SPEAKING, MUTED.
"""
from __future__ import annotations

import math
import random

from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QBrush, QColor, QConicalGradient, QLinearGradient, QPainter, QPainterPath,
    QPen, QRadialGradient,
)

from gui.style import with_alpha


class AIOrbRenderer:
    """State + software renderer for FRIDAY's animated AI orb."""

    def __init__(self):
        self._phase = 0.0
        self._pulse = 0.0
        rng = random.Random(2026)
        self._particles = [
            {
                "orbit": rng.uniform(1.08, 1.62),
                "angle": rng.uniform(0.0, math.tau),
                "speed": rng.uniform(0.22, 0.72) * (1 if rng.random() > 0.45 else -1),
                "tilt": rng.uniform(0.28, 0.72),
                "rot": rng.uniform(0.0, math.pi),
                "size": rng.uniform(1.3, 3.0),
                "purple": rng.random() < 0.48,
                "twinkle": rng.uniform(0.0, math.tau),
            }
            for _ in range(34)
        ]

    def step(self, dt: float, state: str, speaking: bool, muted: bool, amp: float) -> None:
        dt = max(0.0, min(0.08, float(dt)))
        st = (state or "").upper()
        if muted:
            rate = 0.18
        elif speaking:
            rate = 1.9 + amp * 1.4
        elif st in ("THINKING", "PROCESSING"):
            rate = 2.4
        elif st == "LISTENING":
            rate = 1.15 + amp * 0.9
        else:
            rate = 0.55
        self._phase += dt * rate
        self._pulse += dt * (2.6 if speaking else 1.8 if st in ("THINKING", "PROCESSING") else 1.1)

    def paint(
        self,
        p: QPainter,
        cx: float,
        cy: float,
        r: float,
        primary: QColor,
        secondary: QColor,
        white: QColor,
        amp: float,
        state: str,
        speaking: bool,
        muted: bool,
        name: str = "",
    ) -> None:
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = self._phase
        amp = max(0.0, min(1.0, float(amp)))
        breath = 0.5 + 0.5 * math.sin(self._pulse)
        live = not muted and (speaking or amp > 0.03)
        st = (state or "").upper()

        # 1. Outer ambient nebula halo (cyan + purple)
        halo_r = r * (1.78 + 0.12 * breath + (0.28 * amp if live else 0.0))
        halo = QRadialGradient(cx, cy, halo_r)
        halo.setColorAt(0.00, with_alpha(primary, 0.30 if not muted else 0.12))
        halo.setColorAt(0.36, with_alpha(secondary, 0.22 if not muted else 0.08))
        halo.setColorAt(0.68, with_alpha(primary, 0.06))
        halo.setColorAt(1.00, with_alpha(primary, 0.0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(halo))
        p.drawEllipse(QPointF(cx, cy), halo_r, halo_r)

        # 2. Orbiting glowing particles (back pass)
        self._draw_particles(p, cx, cy, r, primary, secondary, white, t, muted, front=False)

        # 3. Voice-reactive radial wave ring
        ring_r = r * (1.16 + 0.04 * breath)
        n_bars = 56
        wave_lines = []
        for i in range(n_bars):
            a = (i / n_bars) * math.tau + t * 0.16
            ca, sa = math.cos(a), math.sin(a)
            wob = 0.5 + 0.5 * math.sin(i * 0.65 + t * 3.2) * math.cos(i * 0.35 - t * 1.9)
            if muted:
                h = r * 0.015
            else:
                base = r * (0.025 + 0.02 * wob)
                if st in ("THINKING", "PROCESSING"):
                    base = r * (0.045 + 0.055 * wob)
                h = base + (r * 0.26 * amp * (0.35 + 0.65 * wob) if live else 0.0)
            wave_lines.append((
                QLineF(cx + ca * ring_r, cy + sa * ring_r,
                       cx + ca * (ring_r + h), cy + sa * (ring_r + h)),
                i % 2 == 0,
            ))
        c_lines = [ln for ln, is_pri in wave_lines if is_pri]
        s_lines = [ln for ln, is_pri in wave_lines if not is_pri]
        pen_c = QPen(with_alpha(primary, 0.32 if muted else 0.45 + 0.45 * amp), 2.0)
        pen_c.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen_c)
        p.drawLines(c_lines)
        pen_s = QPen(with_alpha(secondary, 0.26 if muted else 0.38 + 0.45 * amp), 2.0)
        pen_s.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen_s)
        p.drawLines(s_lines)

        # 4. Rotating tilted energy rings
        ring_specs = (
            (1.36, 0.34, t * 28.0,  primary,   0.52, 1.5),
            (1.24, 0.46, -t * 42.0, secondary, 0.64, 1.8),
            (1.48, 0.24, t * 19.0 + 62.0, primary, 0.36, 1.2),
        )
        for rr, yscale, angle_deg, col, alpha, width in ring_specs:
            p.save()
            p.translate(cx, cy)
            p.rotate(angle_deg)
            rx = r * rr
            ry = rx * yscale
            box = QRectF(-rx, -ry, rx * 2, ry * 2)
            # soft outer glow arc
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(with_alpha(col, alpha * 0.28), width + 4.0))
            p.drawArc(box, int((t * 80) * 16) % (360 * 16), 210 * 16)
            p.setPen(QPen(with_alpha(col, 0.24 if muted else alpha), width))
            p.drawEllipse(box)
            # bright tracer dot on ring
            ta = t * (1.6 if rr < 1.3 else -1.1)
            px, py = math.cos(ta) * rx, math.sin(ta) * ry
            tg = QRadialGradient(px, py, 8.0)
            tg.setColorAt(0.0, with_alpha(white, 0.9 if not muted else 0.3))
            tg.setColorAt(0.4, with_alpha(col, 0.65 if not muted else 0.2))
            tg.setColorAt(1.0, with_alpha(col, 0.0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(tg))
            p.drawEllipse(QPointF(px, py), 8.0, 8.0)
            p.restore()

        # 5. Main glass orb sphere with swirling conic energy sheen
        sr = r * (0.80 + 0.03 * breath + (0.09 * amp if live else 0.0))
        p.save()
        clip = QPainterPath()
        clip.addEllipse(QPointF(cx, cy), sr, sr)
        p.setClipPath(clip)

        # Deep inner sphere base
        base = QRadialGradient(cx, cy, sr, cx - sr * 0.30, cy - sr * 0.32)
        if muted:
            base.setColorAt(0.00, with_alpha(white, 0.25))
            base.setColorAt(0.28, with_alpha(primary, 0.35))
            base.setColorAt(0.76, QColor(14, 12, 28, 220))
            base.setColorAt(1.00, QColor(6, 7, 18, 245))
        else:
            base.setColorAt(0.00, with_alpha(white, 0.72))
            base.setColorAt(0.24, with_alpha(primary, 0.68))
            base.setColorAt(0.62, with_alpha(secondary, 0.56))
            base.setColorAt(0.88, QColor(10, 14, 38, 232))
            base.setColorAt(1.00, QColor(5, 8, 22, 248))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(base))
        p.drawEllipse(QPointF(cx, cy), sr, sr)

        # Rotating plasma ribbons inside sphere
        conic = QConicalGradient(QPointF(cx, cy), (t * 48.0) % 360.0)
        conic.setColorAt(0.00, with_alpha(primary, 0.55 if not muted else 0.12))
        conic.setColorAt(0.25, with_alpha(secondary, 0.50 if not muted else 0.10))
        conic.setColorAt(0.50, with_alpha(primary, 0.08))
        conic.setColorAt(0.75, with_alpha(secondary, 0.55 if not muted else 0.12))
        conic.setColorAt(1.00, with_alpha(primary, 0.55 if not muted else 0.12))
        p.setBrush(QBrush(conic))
        p.drawEllipse(QPointF(cx, cy), sr * 0.94, sr * 0.94)

        # Inner luminous waves
        for k, col in enumerate((primary, secondary)):
            ox = cx + math.cos(t * (1.2 + k * 0.5) + k * 2.1) * sr * 0.24
            oy = cy + math.sin(t * (1.0 + k * 0.4) + k * 1.4) * sr * 0.20
            blob = QRadialGradient(ox, oy, sr * (0.56 + 0.16 * amp))
            blob.setColorAt(0.0, with_alpha(white if k == 0 else col, 0.48 if not muted else 0.14))
            blob.setColorAt(0.45, with_alpha(col, 0.30 if not muted else 0.08))
            blob.setColorAt(1.0, with_alpha(col, 0.0))
            p.setBrush(QBrush(blob))
            p.drawEllipse(QPointF(ox, oy), sr * 0.72, sr * 0.72)

        # Crisp top-left glass specular highlight
        spec = QRadialGradient(cx - sr * 0.34, cy - sr * 0.38, sr * 0.65)
        spec.setColorAt(0.0, with_alpha(white, 0.45 if not muted else 0.18))
        spec.setColorAt(0.45, with_alpha(white, 0.09))
        spec.setColorAt(1.0, with_alpha(white, 0.0))
        p.setBrush(QBrush(spec))
        p.drawEllipse(QPointF(cx - sr * 0.28, cy - sr * 0.30), sr * 0.55, sr * 0.42)
        p.restore()

        # 6. Orb glowing rim border (cyan → purple linear gradient)
        rim = QLinearGradient(cx - sr, cy - sr, cx + sr, cy + sr)
        rim.setColorAt(0.0, with_alpha(primary, 0.92 if not muted else 0.42))
        rim.setColorAt(0.5, with_alpha(white, 0.65 if not muted else 0.22))
        rim.setColorAt(1.0, with_alpha(secondary, 0.92 if not muted else 0.42))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QBrush(rim), 2.0))
        p.drawEllipse(QPointF(cx, cy), sr, sr)

        # 7. Inner pulsing heart core
        hr = sr * (0.24 + 0.10 * breath + (0.18 * amp if live else 0.0))
        heart = QRadialGradient(cx, cy, hr * 1.9)
        heart.setColorAt(0.00, with_alpha(white, 0.95 if not muted else 0.35))
        heart.setColorAt(0.32, with_alpha(primary, 0.65 if not muted else 0.18))
        heart.setColorAt(0.68, with_alpha(secondary, 0.25 if not muted else 0.06))
        heart.setColorAt(1.00, with_alpha(secondary, 0.0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(heart))
        p.drawEllipse(QPointF(cx, cy), hr * 1.9, hr * 1.9)

        # 8. Orbiting glowing particles (front pass)
        self._draw_particles(p, cx, cy, r, primary, secondary, white, t, muted, front=True)

        p.restore()

    def _draw_particles(
        self,
        p: QPainter,
        cx: float,
        cy: float,
        r: float,
        primary: QColor,
        secondary: QColor,
        white: QColor,
        t: float,
        muted: bool,
        front: bool,
    ) -> None:
        p.setPen(Qt.PenStyle.NoPen)
        for pt in self._particles:
            ang = pt["angle"] + t * pt["speed"]
            z = math.sin(ang)
            if (z >= 0) != front:
                continue
            rad = r * pt["orbit"]
            lx = math.cos(ang) * rad
            ly = math.sin(ang) * rad * pt["tilt"]
            cr, sr = math.cos(pt["rot"]), math.sin(pt["rot"])
            x = cx + lx * cr - ly * sr
            y = cy + lx * sr + ly * cr
            tw = 0.55 + 0.45 * math.sin(t * 2.4 + pt["twinkle"])
            depth = 0.4 + 0.6 * ((z + 1.0) * 0.5)
            alpha = (0.20 if muted else 0.72) * tw * depth
            sz = pt["size"] * (0.75 + 0.45 * depth)
            col = secondary if pt["purple"] else primary
            g = QRadialGradient(x, y, sz * 2.6)
            g.setColorAt(0.0, with_alpha(white, min(1.0, alpha * 1.15)))
            g.setColorAt(0.4, with_alpha(col, alpha * 0.75))
            g.setColorAt(1.0, with_alpha(col, 0.0))
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(x, y), sz * 2.6, sz * 2.6)
