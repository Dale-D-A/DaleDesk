"""Opt-in mail summaries. Credentials never belong in the source tree."""

import email
import email.policy
import imaplib
import json
import re
import ssl
import sys
from pathlib import Path
from PyQt5.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)
from PyQt5.QtCore import Qt, QTimer

SERVERS = {"学校邮箱": "imap.qiye.163.com", "163 邮箱": "imap.163.com"}
SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
GMAIL = "https://gmail.googleapis.com/gmail/v1/users/me/"
BOXES = [*SERVERS, "Gmail"]
PRIORITY = re.compile(
    r"报名|活动|考试|作业|截止|提交|比赛|通知|deadline|assignment|due\b|invitation|registration|reminder|action required|competition|managebac",
    re.I,
)


def credentials(root, box, value=None):
    if box not in BOXES:
        raise ValueError()
    name = "mail-" + str(BOXES.index(box))
    import keyring

    if value is None:
        return json.loads(keyring.get_password("DaleDesk", name) or "{}")
    if value:
        keyring.set_password("DaleDesk", name, json.dumps(value))
    elif keyring.get_password("DaleDesk", name):
        keyring.delete_password("DaleDesk", name)


def google_session(root, config=None):
    deps = Path(__file__).parent / "mail_deps"
    if deps.is_dir() and str(deps) not in sys.path:
        sys.path.insert(0, str(deps))
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import AuthorizedSession, Request

    if config:
        from google_auth_oauthlib.flow import InstalledAppFlow

        app = json.loads(Path(config).read_text(encoding="utf8"))["installed"]
        if (
            app["auth_uri"] != "https://accounts.google.com/o/oauth2/auth"
            or app["token_uri"] != "https://oauth2.googleapis.com/token"
        ):
            raise ValueError("Invalid Google desktop app")
        flow = InstalledAppFlow.from_client_config(
            {"installed": app}, SCOPES, autogenerate_code_verifier=True
        )
        auth = flow.run_local_server(
            host="127.0.0.1",
            port=0,
            timeout_seconds=150,
            prompt="consent",
            authorization_prompt_message=None,
        )
    else:
        auth = Credentials.from_authorized_user_info(credentials(root, "Gmail"), SCOPES)
        if not auth.valid:
            auth.refresh(Request())
    if not auth.refresh_token:
        raise ValueError()
    credentials(root, "Gmail", json.loads(auth.to_json()))
    return AuthorizedSession(auth)


def fetch(root, box, config=None):
    if box == "Gmail":
        with google_session(root, config) as session:

            def get(path, **params):
                res = session.get(GMAIL + path, params=params, timeout=12)
                res.raise_for_status()
                return res.json()

            result = []
            for msg in get("messages", labelIds="INBOX", maxResults=15).get(
                "messages", []
            ):
                item = get(
                    "messages/" + msg["id"],
                    format="metadata",
                    metadataHeaders=["From", "Subject"],
                )
                headers = {
                    h["name"].lower(): h["value"] for h in item["payload"]["headers"]
                }
                result.append(
                    (
                        headers.get("subject", ""),
                        headers.get("from", ""),
                        item.get("snippet", ""),
                    )
                )
            return result
    address, code = (config or credentials(root, box))["login"]
    with imaplib.IMAP4_SSL(
        SERVERS[box], 993, ssl_context=ssl.create_default_context(), timeout=15
    ) as conn:
        conn.login(address, code)
        if "ID" in conn.capabilities:
            # NetEase needs a client ID. imaplib does not expose ID directly.
            imaplib.Commands.setdefault("ID", ("AUTH",))
            conn._simple_command("ID", '("name" "DaleDesk" "version" "1.0")')
        if conn.select("INBOX", readonly=True)[0] != "OK":
            raise ValueError()
        status, data = conn.uid("search", None, "ALL")
        if status != "OK":
            raise ValueError()
        ids = data[0].split()[-30:]
        if not ids:
            return []
        status, data = conn.uid(
            "fetch", b",".join(ids), "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])"
        )
        if status != "OK":
            raise ValueError()
        rows = []
        for pair in data:
            if isinstance(pair, tuple):
                msg = email.message_from_bytes(pair[1], policy=email.policy.default)
                rows.append(
                    tuple(str(msg.get(k, "")) for k in ("Subject", "From", "Date"))
                )
        return rows[::-1]


def setup(parent, box):
    if box == "Gmail":
        file, _ = QFileDialog.getOpenFileName(
            parent, "选择 Google Cloud 桌面应用 OAuth 客户端 JSON", "", "JSON (*.json)"
        )
        return file
    dialog = QDialog(parent)
    dialog.setWindowTitle(box + " · " + SERVERS[box])
    form = QFormLayout(dialog)
    addr = QLineEdit()
    code = QLineEdit()
    code.setEchoMode(QLineEdit.Password)
    form.addRow("完整邮箱地址", addr)
    form.addRow("客户端授权码", code)
    form.addRow(QLabel("仅使用邮箱后台生成的专用授权码。"))
    ok = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    ok.accepted.connect(dialog.accept)
    ok.rejected.connect(dialog.reject)
    form.addRow(ok)
    if not dialog.exec_():
        return
    address = addr.text().strip()
    if (
        "@" not in address
        or not code.text().strip()
        or (box == "163 邮箱" and not address.lower().endswith("@163.com"))
    ):
        QMessageBox.warning(parent, "无法连接", "请检查邮箱地址和客户端授权码。")
        return
    return {"login": [address, code.text().strip()]}


class Mail:
    def init_mail(self):
        self.mail_data = {}
        self.mail_status = {}
        self.mail_busy = set()
        self.mail_timer = QTimer(self)
        self.mail_timer.timeout.connect(self.poll_mail)
        self.mail_timer.start(900000)
        if not self.testing:
            QTimer.singleShot(1500, self.poll_mail)

    def marker(self, box):
        return self.root / ("mail-" + str(BOXES.index(box)) + ".enabled")

    def poll_mail(self):
        for box in BOXES:
            if self.marker(box).exists():
                self.load_box(box)

    def load_box(self, box, config=None):
        if box in self.mail_busy:
            return
        self.mail_busy.add(box)
        self.mail_status[box] = "连接中…"
        self.render_mail()
        result = []

        def work():
            try:
                result.extend(fetch(self.root, box, config))
                if config and box != "Gmail":
                    credentials(self.root, box, config)
                self.marker(box).touch()
                return "ok"
            except Exception:
                return "error"

        def done(status):
            self.mail_busy.discard(box)
            if status == "ok":
                self.mail_data[box] = result
                self.mail_status[box] = "已同步 " + str(len(result)) + " 封"
            else:
                self.mail_status[box] = "同步失败，请检查授权或网络"
            self.render_mail()

        self.run(work, done)

    def mail_window(self):
        d = QDialog(self)
        d.setWindowTitle("收件箱")
        d.resize(630, 420)
        layout = QVBoxLayout(d)
        row = QHBoxLayout()
        select = QComboBox()
        select.addItems(BOXES)
        row.addWidget(select)

        def connect():
            box = select.currentText()
            if box not in self.mail_busy:
                data = setup(d, box)
                if data:
                    self.load_box(box, data)

        def disconnect():
            box = select.currentText()
            if box in self.mail_busy:
                return
            if (
                QMessageBox.question(d, "断开连接", "清除此邮箱的本机授权和摘要？")
                != QMessageBox.Yes
            ):
                return
            try:
                credentials(self.root, box, {})
                self.marker(box).unlink(missing_ok=True)
                self.mail_data.pop(box, None)
                self.mail_status.pop(box, None)
            except Exception:
                QMessageBox.warning(d, "断开失败", "请检查本机凭据存储权限。")
            self.render_mail()

        for label, fn in [
            ("连接", connect),
            ("刷新全部", self.poll_mail),
            ("断开", disconnect),
        ]:
            button = QPushButton(label)
            button.clicked.connect(fn)
            row.addWidget(button)
        layout.addLayout(row)
        status = QLabel()
        status.setWordWrap(True)
        layout.addWidget(status)
        listing = QListWidget()
        layout.addWidget(listing)
        layout.addWidget(
            QLabel("★ 按主题和发件人标记活动、作业及通知。双击可加入待办。")
        )

        def add(item):
            self.addtask(item.data(Qt.UserRole))
            self.save()
            status.setText("已加入待办")

        listing.itemDoubleClicked.connect(add)
        self.mail_widgets = (status, listing)
        self.render_mail()
        d.exec_()
        self.mail_widgets = None

    def render_mail(self):
        if not getattr(self, "mail_widgets", None):
            return
        status, listing = self.mail_widgets
        status.setText(
            "    ".join(k + " · " + self.mail_status.get(k, "未连接") for k in BOXES)
        )
        listing.clear()
        rows = [(box, *r) for box, data in self.mail_data.items() for r in data]
        for box, subject, sender, info in sorted(
            rows, key=lambda x: not PRIORITY.search(" ".join(x[1:3]))
        ):
            title = subject or "无主题"
            star = "★ " if PRIORITY.search(subject + " " + sender) else ""
            item = QListWidgetItem(
                star + title + "\n" + box + "  ·  " + sender + "  " + info
            )
            item.setData(Qt.UserRole, title)
            listing.addItem(item)
