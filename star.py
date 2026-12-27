from pathlib import Path
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from PyQt5.QtSvg import QSvgRenderer
from functools import lru_cache

ART = Path(__file__).parent / "art"


@lru_cache(None)
def painting():
    return QPixmap(str(ART / "night.jpg"))


@lru_cache(None)
def icon(key, ink="#415271", size=17):
    names = dict(
        date="calendar-days",
        sort="layers",
        note="book-open",
        tick="check-check",
        left="chevron-left",
        right="chevron-right",
        arrow="arrow-up-right",
        stop="square",
        logo="moon-star",
    )
    if key == "logo":
        ink = "#ffe396"
    if ink == "#48655e":
        ink = "#53679b"
    data = (
        (ART / "package" / "icons" / (names.get(key, key) + ".svg"))
        .read_bytes()
        .replace(b"currentColor", ink.encode())
    )
    svg = QSvgRenderer(data)
    im = QPixmap(3 * size, 3 * size)
    im.fill(Qt.transparent)
    p = QPainter(im)
    svg.render(p)
    p.end()
    im.setDevicePixelRatio(3)
    return QIcon(im)


def sky(w):
    p = QPainter(w)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.drawPixmap(w.rect(), painting(), painting().rect())
    p.fillRect(w.rect(), QColor(9, 22, 52, 84))


class Vista(QFrame):
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 15, 15)
        p.setClipPath(clip)
        ratio = self.height() / self.width()
        h = min(850, int(1000 * ratio))
        p.drawPixmap(self.rect(), painting(), QRect(280, 196 - h // 2, 1000, h))
        g = QLinearGradient(0, 0, self.width() * 0.78, 0)
        g.setColorAt(0, QColor("#0d2143"))
        g.setColorAt(0.43, QColor(13, 33, 67, 218))
        g.setColorAt(1, Qt.transparent)
        p.fillRect(self.rect(), g)


class Panel(QFrame):
    def __init__(self, part):
        super().__init__()
        self.part = part
        self.setObjectName("surface")

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 15, 15)
        p.setClipPath(clip)
        w, h = self.width(), self.height()
        x, y = [(255, 225), (550, 55), (130, 525), (660, 400), (300, 110)][
            self.part % 5
        ]
        p.drawPixmap(self.rect(), painting(), QRect(x, y, 590, 435))
        p.fillRect(self.rect(), QColor(250, 251, 255, 241))
        p.drawPixmap(QRect(0, 0, w, 6), painting(), QRect(x, y, 575, 26))
