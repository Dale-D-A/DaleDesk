from studio import font
from week import SOURCE, CACHE, readbook, style, room
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from PyQt5.QtWidgets import *
import datetime as dt, json


def ink(p, r, s, size, color, bold=False, align=Qt.AlignCenter, latin=False):
    f = font(size, bold)
    p.setFont(f)
    p.setPen(QColor(color))
    p.drawText(r, align, s)


def pill(p, r, c, rad):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(c))
    p.drawRoundedRect(r, rad, rad)


class Day(QWidget):
    chosen = pyqtSignal(str)
    picked = pyqtSignal(int)

    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.offset = 0
        self.hits = []
        self.reload()
        self.setMinimumSize(340, 314)

    def reload(self):
        try:
            self.slots, self.classes = readbook(SOURCE)
            self.cached = False
        except Exception:
            self.slots, self.classes = json.loads(CACHE.read_text(encoding="utf8"))
            self.cached = True

    def sync(self, now):
        self.now = now
        today = now.date()
        self.date = today + dt.timedelta(days=self.offset)
        self.mon = self.date - dt.timedelta(days=self.date.weekday())
        self.entries = []
        self.upcoming = None
        clock = now.strftime("%H:%M")
        for delta in range(8):
            date = today + dt.timedelta(days=delta)
            for d, i, n, t in self.classes:
                if d == date.weekday() and (delta or self.slots[i][0] > clock):
                    self.upcoming = (date, i, t)
                    break
            if self.upcoming:
                break
        for d, i, n, t in self.classes:
            if d != self.date.weekday():
                continue
            a, b = self.slots[i][0], self.slots[i + n - 1][1]
            tag = (
                "正在上课"
                if self.date == today and a <= clock < b
                else "下一节"
                if self.upcoming == (self.date, i, t)
                else ""
            )
            self.entries.append((i, a, b, t, tag))
        self.hits = []
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        self.hits = []
        W, H = self.width(), self.height()
        cw = (W - 16) / 7
        for j in range(7):
            date = self.mon + dt.timedelta(days=j)
            r = QRectF(8 + cw * j, 2, cw, 44)
            on = self.date == date
            if on:
                pill(p, QRectF(r.center().x() - 19, 1, 38, 44), "#303844", 12)
            ink(
                p,
                r.translated(0, -10),
                "一二三四五六日"[j],
                10,
                "#e1e5ed" if on else "#737c8a",
            )
            ink(
                p,
                r.translated(0, 8),
                str(date.day),
                14,
                "white" if on else "#313946",
                False,
                latin=True,
            )
            if date == self.now.date() and not on:
                pill(p, QRectF(r.center().x() - 2, 42, 4, 4), "#596475", 2)
            self.hits.append((r, (date - self.now.date()).days, date.isoformat()))
        if not self.entries:
            ink(
                p,
                QRectF(0, H * 0.39, W, 28),
                "今天没有常规课程" if not self.offset else "当天没有常规课程",
                15,
                "#384152",
                True,
            )
            if self.upcoming:
                day, i, t = self.upcoming
                if day > self.date and self.date >= self.now.date():
                    r = QRectF(12, H * 0.39 + 44, W - 24, 42)
                    pill(p, r, "#deebff", 11)
                    ink(
                        p,
                        r,
                        "下一节   ·   周"
                        + "一二三四五"[day.weekday()]
                        + "  "
                        + self.slots[i][0]
                        + "    "
                        + style(t)[0]
                        + "  "
                        + room(t),
                        12,
                        "#245ea5",
                        True,
                    )
                    self.hits.append((r, (day - self.now.date()).days, "查看下一节课"))
            return
        count = len(self.entries)
        rh = (H - 83) / count
        y = 55
        afternoon = False
        for i, a, b, t, tag in self.entries:
            if i > 5 and not afternoon:
                afternoon = True
                ink(
                    p,
                    QRectF(12, y, W - 24, 21),
                    "午休    " + self.slots[5][0] + " – " + self.slots[5][1],
                    10,
                    "#858d99",
                )
                y += 22
            r = QRectF(9, y + 1, W - 18, rh - 2)
            num = room(t)
            name = style(t)[0]
            if tag:
                active = tag == "正在上课"
                bg, fg = ("#d6f3e6", "#146749") if active else ("#ddebff", "#205ba6")
                pill(p, r, bg, min(11, rh / 3))
                pill(p, QRectF(10, y + rh * 0.27, 3, rh * 0.46), fg, 1.5)
            else:
                fg = "#303844"
                p.setPen(QColor(75, 84, 100, 22))
                p.drawLine(21, int(y + rh), W - 21, int(y + rh))
            left = Qt.AlignLeft | Qt.AlignVCenter

            def cell(x, w):
                return QRectF(x, y, w, rh)

            ink(
                p,
                cell(21, 95),
                a + " – " + b,
                12,
                fg if tag else "#606c7b",
                False,
                left,
                True,
            )
            ink(p, cell(int(W * 0.35), int(W * 0.34)), name, 13, fg, False, left)
            if tag:
                ink(p, cell(W - 136, 68), tag, 11, fg, True)
            ink(
                p,
                cell(W - 70, 48),
                num,
                12,
                fg if tag else "#697281",
                False,
                Qt.AlignRight | Qt.AlignVCenter,
                True,
            )
            self.hits.append((r, t, f"{t}   {a} – {b}"))
            y += rh

    def mouseMoveEvent(self, e):
        tip = next((v for r, t, v in self.hits if r.contains(e.pos())), None)
        self.setCursor(Qt.PointingHandCursor if tip else Qt.ArrowCursor)
        if tip:
            QToolTip.showText(e.globalPos(), tip, self)
        else:
            QToolTip.hideText()

    def mousePressEvent(self, e):
        for r, t, v in self.hits:
            if r.contains(e.pos()):
                if isinstance(t, int):
                    self.picked.emit(t)
                else:
                    self.chosen.emit(t)
                return
