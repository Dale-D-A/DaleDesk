import base64
from contextlib import contextmanager
from PyQt5.QtWidgets import QPlainTextEdit
from PyQt5.QtGui import QTextDocument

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
from PyQt5.QtWidgets import QTabBar
from email.utils import parseaddr, parsedate_to_datetime
from html import unescape

ADS = re.compile(
    r"广告|促销|折扣|优惠|特惠|满减|好物|限时抢|领券|秒杀|大促|拼团|返现|特卖|双十一|买一送|折起|低至|退订|售卖|团购|会员日|专享价|红包|优惠券|折扣码|抢购|最后疯抢|\b(?:sale|coupon|promotional|promo code|discount|shop now|buy now|limited.time offer|black friday|cyber monday|special offer|free trial|save big)\b|\d+\s*%\s*off",
    re.I,
)
OTP = re.compile(
    r"验证码|校验码|动态口令|动态密码|登录码|安全码|一次性密码|身份验证代码|\b(?:otp|(?:verification|security|sign.in|log.in|login|confirmation|one.time|authentication|access|pass)\s*(?:code|pin|password)|passcode|your code is)\b",
    re.I,
)
SCHOOL = re.compile(
    r"考试|作业|测验|调课|停课|放假|返校|开学|家长会|班会|校车|课表|选课|教务|年级|校园|学生会|升学|奖学金|教师|成绩单|课程安排|学校通知|交作业|校园卡|请假|考场|补课|课堂|\b(?:school|campus|homework|assignment|exam|quiz|syllabus|timetable|managebac|class schedule|report card|scholarship|admissions|coursework|parent.teacher|deadline|action required)\b",
    re.I,
)
EVENT = re.compile(
    r"志愿者|志愿服务|社团|报名|讲座|研学|夏令营|冬令营|竞赛|比赛|赛事|活动安排|活动通知|活动邀请|校外活动|邀请函|参赛|参会|面试|录取|研讨会|工作坊|训练营|签到提醒|开幕式|招新|集训|实践项目|\b(?:event|competition|tournament|workshop|webinar|conference|invitation|invited|volunteer|club|hackathon|olympiad|registration|orientation|summer camp|internship|robotics|FRC|CAS|ISEF|seminar|interview|meeting|RSVP)\b",
    re.I,
)


def classify(box, subject, sender, preview="", school_domain=""):
    domain = parseaddr(sender)[1].rpartition("@")[2].lower()
    if (
        (
            school_domain
            and (domain == school_domain or domain.endswith("." + school_domain))
        )
        or domain in ("managebac.com", "managebac.cn")
        or domain.endswith((".managebac.com", ".managebac.cn"))
    ):
        return (
            "验证码"
            if OTP.search(subject + " " + preview)
            else "校内来信"
            if "managebac" not in domain
            else "ManageBac"
        )
    if ADS.search(subject):
        return ""
    if OTP.search(subject):
        return "验证码"
    if ADS.search(sender + " " + preview):
        return ""
    if OTP.search(preview):
        return "验证码"
    if EVENT.search(subject + " " + preview):
        return "活动"
    if SCHOOL.search(subject + " " + sender + " " + preview):
        return "学业"
    if domain.endswith(
        (".edu", ".edu.cn", ".ac.uk", ".managebac.com", ".managebac.cn")
    ) or domain in ("managebac.cn", "managebac.com"):
        return "学校通知"
    if box == "学校邮箱" and re.search(
        r"通知|公告|提醒|安排|通告|announcement|notice|reminder|update", subject, re.I
    ):
        return "学校通知"
    return ""


def format_info(box, info):
    if box == "Gmail":
        return unescape(info)
    try:
        return parsedate_to_datetime(info).astimezone().strftime("%m/%d %H:%M")
    except (TypeError, ValueError, OverflowError):
        return ""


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
            timeout_seconds=900,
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
                        msg["id"],
                    )
                )
            return result
    with mailbox(root, box, config) as (conn, validity):
        status, data = conn.uid("search", None, "ALL")
        if status != "OK":
            raise ValueError()
        limit = 100 if box == BOXES[0] else 30
        ids = data[0].split()[-limit:]
        if not ids:
            return []
        status, data = conn.uid(
            "fetch",
            b",".join(ids),
            "(UID BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])",
        )
        if status != "OK":
            raise ValueError()
        rows = []
        for pair in data:
            if isinstance(pair, tuple):
                match = re.search(rb"\bUID\s+(\d+)", pair[0], re.I)
                if not match:
                    raise ValueError("missing UID")
                msg = email.message_from_bytes(pair[1], policy=email.policy.default)
                rows.append(
                    tuple(str(msg.get(k, "")) for k in ("Subject", "From", "Date"))
                    + (validity + ":" + match[1].decode(),)
                )
        return rows[::-1]


@contextmanager
def mailbox(root, box, config=None):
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
        validity = conn.response("UIDVALIDITY")[1][0]
        if not validity:
            raise ValueError("missing UIDVALIDITY")
        yield conn, validity.decode()


LIMIT = 16 * 1024 * 1024


def read_body(root, box, key):
    if box == "Gmail":
        if not re.fullmatch("[a-zA-Z0-9_-]+", key):
            raise ValueError()
        with google_session(root) as session:
            url = GMAIL + "messages/" + key
            meta = session.get(
                url, params={"format": "minimal", "fields": "sizeEstimate"}, timeout=15
            )
            meta.raise_for_status()
            if meta.json().get("sizeEstimate", 0) > LIMIT:
                raise OverflowError()
            response = session.get(
                url, params={"format": "raw", "fields": "raw"}, timeout=25
            )
            response.raise_for_status()
            raw = base64.urlsafe_b64decode(response.json()["raw"] + "===")
    else:
        expected, uid = key.split(":")
        if not uid.isdigit():
            raise ValueError()
        with mailbox(root, box) as (conn, validity):
            if validity != expected:
                raise ValueError()
            status, parts = conn.uid("fetch", uid, f"(UID BODY.PEEK[]<0.{LIMIT + 1}>)")
            if status != "OK":
                raise ValueError()
            raw = next(pair[1] for pair in parts if isinstance(pair, tuple))
    if len(raw) > LIMIT:
        raise OverflowError()
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    body = msg.get_body(preferencelist=("plain", "html"))
    if body is None:
        return "没有可显示的文字正文。", False
    try:
        text = body.get_content()
    except LookupError:
        text = body.get_payload(decode=True).decode("utf8", "replace")
    return text, body.get_content_subtype() == "html"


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
        self.school_domain = ""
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
        domains = []

        def work():
            try:
                login = config
                if box == BOXES[0]:
                    login = config or credentials(self.root, box)
                    domains.append(login["login"][0].rpartition("@")[2].lower())
                result.extend(fetch(self.root, box, login))
                if config and box != "Gmail":
                    credentials(self.root, box, config)
                self.marker(box).touch()
                return "ok"
            except Exception:
                return "error"

        def done(status):
            self.mail_busy.discard(box)
            if status == "ok":
                if domains:
                    self.school_domain = domains[0]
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
        select = QTabBar()
        select.setExpanding(True)
        select.setDrawBase(False)
        select.setStyleSheet(
            "QTabBar::tab{padding:8px 14px;color:#495e80;background:#e5ebf5;border-radius:7px;margin:2px}QTabBar::tab:selected{background:#233e69;color:white}"
        )
        for name in BOXES:
            select.addTab(name)
        select.setCurrentIndex(getattr(self, "mail_index", 0))
        layout.addWidget(select)

        def selected():
            return BOXES[select.currentIndex()]

        def refresh():
            box = selected()
            if self.marker(box).exists():
                self.load_box(box)

        buttons = []

        def connect():
            box = selected()
            if box not in self.mail_busy:
                data = setup(d, box)
                if data:
                    self.load_box(box, data)

        def disconnect():
            box = selected()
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
                if box == BOXES[0]:
                    self.school_domain = ""
                self.mail_data.pop(box, None)
                self.mail_status.pop(box, None)
            except Exception:
                QMessageBox.warning(d, "断开失败", "请检查本机凭据存储权限。")
            self.render_mail()

        for label, fn in [("连接", connect), ("刷新", refresh), ("断开", disconnect)]:
            button = QPushButton(label)
            button.clicked.connect(fn)
            row.addWidget(button)
            buttons.append(button)
        self.filtered_button = QPushButton("查看已过滤")
        self.filtered_button.setCheckable(True)
        self.filtered_button.toggled.connect(self.render_mail)
        row.addWidget(self.filtered_button)
        layout.addLayout(row)
        status = QLabel()
        status.setWordWrap(True)
        layout.addWidget(status)
        listing = QListWidget()
        layout.addWidget(listing)
        footer = QHBoxLayout()
        footer.addWidget(QLabel("双击阅读正文 · 验证码不写入待办"))
        footer.addStretch()
        add = QPushButton("加入待办")
        add.setObjectName("primary")
        add.hide()
        footer.addWidget(add)
        layout.addLayout(footer)

        def selected_task():
            items = listing.selectedItems()
            return items[0].data(Qt.UserRole) if items else None

        def update_action():
            title = selected_task()
            add.setVisible(bool(title))
            exists = any(t == title for t, _ in self.entries())
            add.setEnabled(not exists)
            add.setText("已加入待办" if exists else "加入待办")

        def save_task():
            title = selected_task()
            if title and not any(t == title for t, _ in self.entries()):
                self.addtask(title)
                self.save()
                update_action()

        listing.itemSelectionChanged.connect(update_action)
        add.clicked.connect(save_task)
        listing.itemDoubleClicked.connect(
            lambda item: self.open_message(d, *item.data(Qt.UserRole + 1))
        )
        self.mail_widgets = (status, listing, select, buttons)
        select.currentChanged.connect(self.render_mail)
        self.render_mail()
        d.exec_()
        self.mail_widgets = None
        d.deleteLater()

    def open_message(self, parent, box, key, title, sender):
        dialog = QDialog(parent)
        dialog.setWindowTitle(box + " · 阅读邮件")
        dialog.resize(650, 490)
        layout = QVBoxLayout(dialog)
        for text in (title, sender):
            label = QLabel()
            label.setTextFormat(Qt.PlainText)
            label.setText(text)
            label.setWordWrap(True)
            label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            layout.addWidget(label)
        view = QPlainTextEdit()
        view.setReadOnly(True)
        view.setPlainText("正在读取正文…")
        layout.addWidget(view)
        result = []

        def work():
            try:
                result.append(read_body(self.root, box, key))
                return "ok"
            except OverflowError:
                return "邮件含附件超过 16 MB，请在原邮箱阅读。"
            except Exception:
                return "暂时无法读取正文，请刷新收件箱后重试。"

        def done(state):
            if not active:
                return
            if state != "ok":
                view.setPlainText(state)
                return
            text, html = result[0]
            if html:
                doc = QTextDocument()
                doc.setHtml(text)
                text = doc.toPlainText()
            view.setPlainText(text.strip() or "没有可显示的文字正文。")

        QTimer.singleShot(0, lambda: self.run(work, done))
        active = True
        dialog.exec_()
        active = False
        dialog.deleteLater()

    def render_mail(self, *args):
        if not getattr(self, "mail_widgets", None):
            return
        status, listing, select, buttons = self.mail_widgets
        if select.currentIndex() != getattr(self, "mail_index", 0):
            self.filtered_button.setChecked(False)
        self.mail_index = select.currentIndex()
        box = BOXES[self.mail_index]
        linked = self.marker(box).exists()
        busy = box in self.mail_busy
        for i, button in enumerate(buttons):
            button.setEnabled(not busy and (i == 0 or linked))
        buttons[0].setText("重新连接" if linked else "连接")
        filtered = self.filtered_button.isChecked()
        hidden = 0
        previous = listing.currentItem()
        old = (
            previous.data(Qt.UserRole + 1)[:2]
            if previous and previous.isSelected()
            else None
        )
        listing.clear()
        for subject, sender, info, key in self.mail_data.get(box, []):
            category = classify(
                box, subject, sender, info if box == "Gmail" else "", self.school_domain
            )
            if not category:
                hidden += 1
            if bool(category) == filtered:
                continue
            category = category or "已过滤"
            title = subject or "无主题"
            detail = format_info(box, info)
            item = QListWidgetItem(
                "【" + category + "】 " + title + "\n  " + sender + "   " + detail
            )
            if category != "验证码":
                item.setData(Qt.UserRole, title)
            item.setData(Qt.UserRole + 1, [box, key, title, sender])
            listing.addItem(item)
            if old == [box, key]:
                listing.setCurrentItem(item)
        state = self.mail_status.get(box, "等待同步" if linked else "未连接")
        self.filtered_button.setText(
            "返回重要邮件" if filtered else f"查看已过滤 ({hidden})"
        )
        count = listing.count()
        if filtered:
            status.setText(f"{state}    ·    已过滤 {count} 封")
            return
        status.setText(
            state
            + "    ·    "
            + (str(count) + " 封重要邮件" if count else "暂无重要邮件")
        )
