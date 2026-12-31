from PyQt5.QtWidgets import *
from PyQt5.QtGui import *
from PyQt5.QtCore import *

from star import icon


def font(px, medium=False):
    f = QFont("Microsoft YaHei UI", -1, QFont.Medium if medium else QFont.Normal)
    f.setPixelSize(px)
    f.setHintingPreference(QFont.PreferNoHinting)
    f.setStyleStrategy(QFont.PreferAntialias)
    return f


def heading(t, key):
    w = QWidget()
    l = QHBoxLayout(w)
    l.setContentsMargins(0, 0, 0, 0)
    l.setSpacing(7)
    mark = QLabel()
    mark.setPixmap(icon(key, "#48655e", 16).pixmap(32, 32))
    mark.setScaledContents(True)
    mark.setFixedSize(16, 16)
    l.addWidget(mark)
    w.title = QLabel(t)
    w.title.setObjectName("head")
    l.addWidget(w.title)
    return w


class ScheduleList(QStyledItemDelegate):
    def sizeHint(self, opt, index):
        return QSize(100, 42)

    def paint(self, p, opt, index):
        p.save()
        r = opt.rect.adjusted(2, 0, -5, 0)
        v = index.data().split("\n", 1)
        if len(v) == 2:
            stamp, name = v
            day = stamp[:5].replace("-", "/")
            detail = stamp[6:]
        else:
            day = ""
            name = v[0]
            detail = ""
        p.setFont(font(12, True))
        p.setPen(QColor("#41598b"))
        p.drawText(r, Qt.AlignLeft | Qt.AlignVCenter, day)
        a = r.adjusted(53, 0, 0, 0)
        p.setFont(font(12))
        p.setPen(QColor("#242d34"))
        p.drawText(
            a.translated(0, -8),
            Qt.AlignLeft | Qt.AlignVCenter,
            p.fontMetrics().elidedText(name, Qt.ElideRight, a.width()),
        )
        p.setFont(font(10))
        p.setPen(QColor("#64717b"))
        p.drawText(a.translated(0, 8), Qt.AlignLeft | Qt.AlignVCenter, detail)
        p.setPen(QColor(50, 70, 80, 18))
        p.drawLine(r.bottomLeft(), r.bottomRight())
        p.restore()
