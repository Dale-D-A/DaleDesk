import campus, os
from pathlib import Path
from inbox import Inbox, downloads, stamp
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from PyQt5.QtWidgets import *


def button(text, fn):
    b = QPushButton(text)
    b.clicked.connect(lambda _: fn())
    b.setCursor(Qt.PointingHandCursor)
    return b


class Connections:
    def init_links(self, root, ib, rules, sub):
        self.root = root
        self.school = ib / "IB G11"
        self.subjects = {v: k for k, v in sub.items()}
        self.subjects.update({"FRC": "FRC", "待确认": "", "其他 IB 资料": ""})
        self.testing = "DESK_TEST_DIR" in os.environ
        self.inbox = Inbox(
            root, root / "Downloads" if self.testing else downloads(), rules
        )
        self.reported = None
        self.exitRequested = False
        self.monitoring = True
        self.syncing = False
        self.syncFailed = False
        self.tray = None
        if self.testing:
            return
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(QApplication.windowIcon(), self)
            self.tray.setToolTip("Dale Desk · 检测下载中")
            menu = QMenu(self)
            menu.addAction("显示 Dale Desk", self.bring)
            menu.addAction("查看新下载", lambda: self.bring(1))
            menu.addAction("退出并停止检测", self.quitDesk)
            self.tray.setContextMenu(menu)
            self.tray.activated.connect(
                lambda why: self.bring() if why == QSystemTrayIcon.Trigger else None
            )
            self.tray.messageClicked.connect(lambda: self.bring(1))
            self.tray.show()
        self.syncTimer = QTimer(self)
        self.syncTimer.timeout.connect(self.sync)
        self.syncTimer.start(15 * 60 * 1000)
        self.downloadTimer = QTimer(self)
        self.downloadTimer.timeout.connect(self.scan)
        self.downloadTimer.start(5000)
        self.scan()
        QTimer.singleShot(600, self.sync)
        self.wakeTimer = QTimer(self)
        self.wakeTimer.timeout.connect(self.wake)
        self.wakeTimer.start(600)

    def wake(self):
        path = self.root / "显示窗口"
        if path.exists():
            path.unlink(missing_ok=True)
            self.bring()

    def bring(self, n=None):
        if n is not None:
            self.goto(n)
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()

    def quitDesk(self):
        if self.rec or self.workers:
            self.bring()
            QMessageBox.information(
                self, "暂时不能退出", "录音或后台处理结束后再退出。"
            )
            return
        self.exitRequested = True
        if self.tray:
            self.tray.hide()
        self.close()
        QApplication.quit()

    def scan(self):
        if not self.monitoring:
            return
        try:
            hits = self.inbox.scan()
        except OSError:
            self.notice.setText("下载目录暂不可用，稍后重试")
            return
        if hits and self.tray:
            self.tray.showMessage(
                "发现可能的 IB 资料",
                hits[0]
                + (" 等 %d 项" % len(hits) if len(hits) > 1 else "")
                + " · 点此确认分类",
                QSystemTrayIcon.Information,
                5500,
            )
        self.updateInbox()

    def updateInbox(self):
        pending = self.inbox.state["pending"]
        n = len(pending)
        self.nav[1].setText("文件分类" + (f" · {n}" if n else ""))
        self.notice.setText(
            ("检测中" if self.monitoring else "已暂停") + f"   ·   下载    {n} 项待确认"
        )
        self.notice.setToolTip(str(self.inbox.path))
        self.suggestions.setText(f"下载建议 ({n})")
        if (
            self.suggestions.isChecked()
            and tuple(pending) != self.reported
            and self.copy.isEnabled()
        ):
            self.reported = tuple(pending)
            self.populate(
                [
                    (self.inbox.path / name, group, key)
                    for key, (name, group) in pending.items()
                ]
            )

    def switchWatch(self):
        self.monitoring = not self.monitoring
        self.pauseWatch.setText("暂停检测" if self.monitoring else "继续检测")
        if self.monitoring:
            self.scan()
        elif self.inbox.state:
            self.updateInbox()
        if self.tray:
            self.tray.setToolTip(
                "Dale Desk · " + ("检测下载中" if self.monitoring else "检测已暂停")
            )

    def showSuggestions(self):
        self.suggestions.setChecked(True)
        self.reported = None
        if self.inbox.state is not None:
            self.updateInbox()

    def populate(self, items):
        auto = self.suggestions.isChecked()
        table = self.table
        old = {
            table.item(i, 0).data(Qt.UserRole): (
                table.item(i, 0).checkState(),
                table.cellWidget(i, 2).currentText(),
            )
            for i in range(table.rowCount())
            if table.item(i, 0).data(Qt.UserRole)
        }
        table.setRowCount(0)
        table.setRowCount(len(items))
        self.emptyFiles.setVisible(not items)
        self.ignore.setVisible(auto)
        self.copy.setText("确认复制到 IB" if auto else "复制到独立归档")
        self.info.setText(
            "勾选并确认后才会复制到 IB G11。原文件保留。"
            if auto
            else "手动选择的文件复制到我的资料 / 分类归档。"
        )
        for i, (p, g, key) in enumerate(items):
            it = QTableWidgetItem()
            it.setData(Qt.UserRole, key)
            it.setData(Qt.UserRole + 1, str(p))
            checked, g = old.get(
                key, (Qt.Unchecked if auto or g == "待确认" else Qt.Checked, g)
            )
            it.setCheckState(checked)
            table.setItem(i, 0, it)
            name = QTableWidgetItem(p.name)
            name.setToolTip(str(p))
            table.setItem(i, 1, name)
            cb = QComboBox()
            cb.addItems(list(self.subjects) if auto else self.manualGroups)
            cb.setCurrentText(g)

            def tip(_, box=cb):
                box.setToolTip(
                    str(self.school / self.subjects[box.currentText()])
                    if auto
                    else box.currentText()
                )

            tip(0)
            cb.currentIndexChanged.connect(tip)
            cb.currentIndexChanged.connect(
                lambda _, item=it: item.setCheckState(Qt.Checked)
            )
            table.setCellWidget(i, 2, cb)

    def selectedFiles(self):
        t = self.table
        return [
            (
                Path(t.item(i, 0).data(Qt.UserRole + 1)),
                t.cellWidget(i, 2).currentText(),
                t.item(i, 0).data(Qt.UserRole),
            )
            for i in range(t.rowCount())
            if t.item(i, 0).checkState()
        ]

    def ignoreFiles(self):
        jobs = self.selectedFiles()
        if not jobs:
            self.info.setText("先勾选不需要归档的文件。")
            return
        self.inbox.dismiss([key for p, g, key in jobs if key])
        self.updateInbox()

    def confirmFiles(self, archive):
        jobs = self.selectedFiles()
        if not jobs:
            self.info.setText("请先勾选要归档的文件。")
            return
        auto = self.suggestions.isChecked()
        if auto:
            if any(g == "待确认" for p, g, k in jobs):
                self.info.setText("请为待确认的文件选一个科目或「其他 IB 资料」。")
                return
            preview = "\n".join(
                f"{p.name}   →   IB G11 / {self.subjects[g]}" for p, g, k in jobs
            )
            dlg = QMessageBox(
                QMessageBox.Question,
                "确认归档",
                f"复制 {len(jobs)} 项，下载原件保留。\\n".replace("\\n", "\n")
                + preview[:660],
                QMessageBox.Yes | QMessageBox.Cancel,
                self,
            )
            dlg.setTextFormat(Qt.PlainText)
            dlg.setDefaultButton(QMessageBox.Cancel)
            dlg.setDetailedText(preview)
            if dlg.exec_() != QMessageBox.Yes:
                return
        finished = []

        def work():
            ok = dup = 0
            errors = []
            for p, g, key in jobs:
                try:
                    dest = None
                    if auto:
                        dest = self.school / self.subjects[g]
                        if p.is_symlink() or stamp(p) != key:
                            raise ValueError("文件已变化，请重新确认")
                        if not dest.is_dir() or not dest.resolve().is_relative_to(
                            self.school.resolve()
                        ):
                            raise ValueError("科目目录不可用")
                    if archive(p, g, dest):
                        ok += 1
                    else:
                        dup += 1
                    if key:
                        finished.append(key)
                except (OSError, ValueError) as ex:
                    errors.append(str(ex))
            return f"已复制 {ok} 项，重复 {dup} 项，失败 {len(errors)} 项。" + (
                errors[0] if errors else ""
            )

        def done(msg):
            self.copy.setEnabled(True)
            self.ignore.setEnabled(True)
            if auto:
                self.inbox.dismiss(finished)
                self.updateInbox()
            self.info.setText(msg)

        self.copy.setEnabled(False)
        self.ignore.setEnabled(False)
        self.run(work, done)

    def configure_calendar(self):
        if self.syncing:
            return
        value, ok = QInputDialog.getText(
            self,
            "ManageBac",
            "粘贴学生日历订阅链接，留空可断开并清除日历缓存。",
            QLineEdit.Password,
        )
        if not ok:
            return
        try:
            import keyring

            if value.strip():
                keyring.set_password(
                    "DaleDesk", "calendar", campus.validate(value.strip())
                )
            elif campus.secret():
                keyring.delete_password("DaleDesk", "calendar")
            (self.root / "calendar.json").unlink(missing_ok=True)
            flag = self.root / "calendar.enabled"
            if value.strip():
                flag.touch()
            else:
                flag.unlink(missing_ok=True)
            self.syncFailed = False
            self.refresh()
            self.sync()
        except Exception:
            QMessageBox.warning(
                self, "设置失败", "请检查 ManageBac 订阅链接和Windows 凭据管理器权限。"
            )

    def manual_sync(self):
        if (self.root / "calendar.enabled").exists():
            self.sync()
        else:
            self.configure_calendar()

    def openMB(self, name="", url=""):
        try:
            site = campus.origin(campus.secret())
        except Exception:
            return self.configure_calendar()
        QDesktopServices.openUrl(
            QUrl(url if url.startswith(site + "student/") else site)
        )

    def sync(self):
        if self.syncing or not (self.root / "calendar.enabled").exists():
            return
        self.syncing = True
        self.syncBtn.setEnabled(False)
        self.syncBtn.setText("同步中")

        def done(result):
            self.syncing = False
            self.syncFailed = result != "ok"
            self.syncBtn.setEnabled(True)
            self.refresh()

        self.run(lambda: campus.sync(self.root), done)

    def agenda(self, local, now):
        at, events = campus.cache(self.root)
        if not self.syncing:
            self.syncBtn.setText("重试" if self.syncFailed else "同步")
        msg = (
            "上次成功 " + at if at else "尚未同步"
        ) + " · 每 15 分钟更新，点击日程查看详情。"
        self.syncBtn.setToolTip(msg)
        pos = self.events.verticalScrollBar().value()
        self.events.clear()
        for entry in campus.merge(local, events, now.strftime("%Y-%m-%d %H:%M")):
            t, n, src, desc, loc, url = entry
            it = QListWidgetItem(t[5:] + "\n" + n)
            it.setData(Qt.UserRole, entry)
            it.setToolTip(n + " · " + src + "\n" + t + "  " + loc + "\n" + msg)
            self.events.addItem(it)
        if not self.events.count():
            self.events.addItem("暂无近期安排")
        self.events.verticalScrollBar().setValue(pos)

    def taskList(self):
        d = QDialog(self)
        d.resize(600, 455)
        d.setWindowTitle("Tasks & Deadlines")
        l = QVBoxLayout(d)
        l.addWidget(QLabel("学校订阅  ·  点击任务查看说明"))
        view = QListWidget()
        view.setWordWrap(True)
        l.addWidget(view)
        for i in range(self.events.count()):
            m = self.events.item(i).data(Qt.UserRole)
            if not m or "ManageBac" not in m[2]:
                continue
            item = QListWidgetItem(m[0] + "     " + m[1])
            item.setData(Qt.UserRole, m)
            view.addItem(item)
        view.itemClicked.connect(self.detail)
        at, _ = campus.cache(self.root)
        l.addWidget(
            QLabel(
                ("上次更新 " + at if at else "尚未同步")
                + "   ·   仅显示日历已发布的未到期项目"
            )
        )
        l.addWidget(button("需要时打开学校原页", lambda: self.openMB()))
        d.exec_()

    def detail(self, it):
        entry = it.data(Qt.UserRole)
        if not entry:
            return
        t, n, src, body, loc, url = entry
        d = QDialog(self)
        d.setWindowTitle("日程详情")
        d.resize(540, 395)
        l = QVBoxLayout(d)
        l.setContentsMargins(20, 18, 20, 18)
        l.setSpacing(12)

        def title(s, key):
            w = QLabel()
            w.setTextFormat(Qt.PlainText)
            w.setText(s)
            w.setWordWrap(True)
            w.setObjectName(key)
            w.setTextInteractionFlags(Qt.TextSelectableByMouse)
            l.addWidget(w)

        title(n, "title")
        title(t + "   " + loc + "    ·    " + src, "dim")
        note = QPlainTextEdit()
        note.setReadOnly(True)
        note.setPlainText(
            __import__("re").sub(
                r"(?<=[.:。])(?=[1-9][.、][A-Za-z一-龥])", "\n\n", body
            )
            or "订阅没有提供老师说明，请打开学校原页。"
        )
        l.addWidget(note)
        if "ManageBac" in src:
            at, _ = campus.cache(self.root)
            title("日历摘要可能不完整，附件请在学校原页下载。上次同步 " + at, "dim")
        bar = QHBoxLayout()
        bar.addWidget(button("复制标题", lambda: QApplication.clipboard().setText(n)))
        bar.addStretch()
        op = button("学校原页", lambda: self.openMB(n, url))
        op.setObjectName("primary")
        bar.addWidget(op)
        l.addLayout(bar)
        d.exec_()
