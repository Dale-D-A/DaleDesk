from PyQt5.QtCore import Qt, QRect, pyqtSignal
from PyQt5.QtGui import QPainter, QPen, QColor
from PyQt5.QtWidgets import QListWidget, QAbstractItemView, QMenu


class TaskList(QListWidget):
    canUndo = pyqtSignal(bool)
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.history = []
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setStyleSheet("QListWidget::item {padding-right: 26px;}")
        self.setToolTip("点击右侧 × 删除，双击文字修改")
        self.setMouseTracking(True)

    def target(self, item):
        r = self.visualItemRect(item)
        return QRect(self.viewport().width() - 24, r.y(), 24, r.height())

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.Antialiasing)
        for i in range(self.count()):
            r = self.target(self.item(i))
            if not event.rect().intersects(r):
                continue
            hovered = r.contains(self.viewport().mapFromGlobal(self.cursor().pos()))
            p.setPen(
                QPen(
                    QColor("#bf4141" if hovered else "#73829a"),
                    1.5,
                    Qt.SolidLine,
                    Qt.RoundCap,
                )
            )
            x, y = r.center().x(), r.center().y()
            p.drawLine(x - 4, y - 4, x + 4, y + 4)
            p.drawLine(x - 4, y + 4, x + 4, y - 4)
        p.end()

    def on_cross(self, pos):
        item = self.itemAt(pos)
        return item is not None and self.target(item).contains(pos)

    def mouseMoveEvent(self, event):
        self.viewport().setCursor(
            Qt.PointingHandCursor if self.on_cross(event.pos()) else Qt.ArrowCursor
        )
        self.viewport().update()
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event):
        self.pressed_item = None
        if event.button() == Qt.LeftButton and self.on_cross(event.pos()):
            self.pressed_item = self.itemAt(event.pos())
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        pressed = getattr(self, "pressed_item", None)
        self.pressed_item = None
        if pressed is not None:
            if (
                event.button() == Qt.LeftButton
                and self.itemAt(event.pos()) is pressed
                and self.on_cross(event.pos())
            ):
                self.remove_rows([self.row(pressed)])
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if not self.on_cross(event.pos()):
            super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event):
        if self.state() != QAbstractItemView.EditingState and event.key() in (
            Qt.Key_Delete,
            Qt.Key_Backspace,
        ):
            self.remove_rows([self.row(item) for item in self.selectedItems()])
            return
        super().keyPressEvent(event)

    def contextMenuEvent(self, event):
        item = self.itemAt(event.pos())
        if item is None:
            return
        menu = QMenu(self)
        delete = menu.addAction("删除这条待办")
        if menu.exec_(event.globalPos()) == delete:
            self.remove_rows([self.row(item)])
        menu.deleteLater()

    def remove_rows(self, rows):
        removed = [
            (i, self.takeItem(i))
            for i in sorted(set(rows), reverse=True)
            if 0 <= i < self.count()
        ]
        if removed:
            self.history.append(removed)
            self.history = self.history[-20:]
            self.canUndo.emit(True)
            self.changed.emit()

    def undo_delete(self):
        if not self.history:
            return
        for i, item in reversed(self.history.pop()):
            self.insertItem(i, item)
        self.scrollToItem(item)
        self.canUndo.emit(bool(self.history))
        self.changed.emit()
