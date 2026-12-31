import os, tempfile, sys
from unittest.mock import patch

tmp = tempfile.TemporaryDirectory()
os.environ["DESK_TEST_DIR"] = tmp.name
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from desk import Desk, ROOT, STYLE, QApplication, QTimer, QDialog
import mail_view
from pathlib import Path

app = QApplication([])
app.setStyleSheet(STYLE)
(ROOT / "欢迎完成").touch()
w = Desk()
w.show()
for i in range(4):
    w.goto(i)
    app.processEvents()
    assert w.stack.currentIndex() == i
w.goto(0)
import desk


def trigger_folders(menu, *args):
    for action in menu.actions():
        if action.isSeparator():
            break
        action.trigger()


with (
    patch.object(desk.QMenu, "exec_", trigger_folders),
    patch.object(desk, "showfile") as opened,
):
    w.menu()
    expected = [ROOT, desk.IB] + [desk.IB / "IB G11" / k for k in desk.SUB]
    assert [c.args[0] for c in opened.call_args_list] == expected
    print("Folder actions OK:", len(expected))

assert not w.mail_data
with patch.object(w, "load_box") as read:
    w.poll_mail()
    read.assert_not_called()
w.school_domain = "academy.example"
assert (
    mail_view.classify(
        "学校邮箱", "Tomorrow", "Teacher <t@academy.example>", "", w.school_domain
    )
    == "校内来信"
)
assert not mail_view.classify(
    "学校邮箱", "Tomorrow", "t@fake-academy.example", "", w.school_domain
)
assert mail_view.classify("学校邮箱", "Book sale", "t@managebac.com") == "ManageBac"
w.mail_data = {
    "学校邮箱": [("校车通知", "Teacher", ""), ("活动报名限时优惠", "shop", "")],
    "163 邮箱": [("验证码 123456", "service", ""), ("新品广告", "store", "")],
    "Gmail": [
        ("Hello", "Club", ""),
        ("Assignment due", "Teacher", ""),
        ("Registration", "offers", "50% off"),
    ],
}


for box, rows in w.mail_data.items():
    w.mail_data[box] = [(*entry, str(i)) for i, entry in enumerate(rows)]


def check_mail():
    status, listing, select, buttons = w.mail_widgets
    assert listing.count() == 1 and "校车" in listing.item(0).text()
    w.filtered_button.click()
    assert listing.count() == 1 and "优惠" in listing.item(0).text()
    select.setCurrentIndex(1)
    assert not w.filtered_button.isChecked()
    assert listing.count() == 1 and "验证码" in listing.item(0).text()
    listing.setCurrentRow(0)
    add = next(
        b
        for b in listing.window().findChildren(desk.QPushButton)
        if b.text() == "加入待办"
    )
    assert not add.isVisible()
    select.setCurrentIndex(2)
    listing.setCurrentRow(0)
    assert add.isVisible()

    def inspect():
        dialog = QApplication.activeModalWidget()
        assert dialog.findChild(desk.QPlainTextEdit).toPlainText() == "Test body"
        dialog.accept()

    with (
        patch.object(mail_view, "read_body", return_value=("<p>Test body</p>", True)),
        patch.object(w, "run", lambda fn, done: done(fn())),
    ):
        QTimer.singleShot(80, inspect)
        listing.itemDoubleClicked.emit(listing.item(0))
    assert not w.entries()
    add.click()
    assert not add.isEnabled()
    QApplication.activeModalWidget().accept()


QTimer.singleShot(30, check_mail)
w.mail_window()
assert w.entries()[0][0] == "Assignment due"
from PyQt5.QtTest import QTest
from PyQt5.QtCore import Qt
import json

app.processEvents()
tasks = w.tasks
QTest.mouseClick(
    tasks.viewport(), Qt.LeftButton, pos=tasks.target(tasks.item(0)).center()
)
assert not w.entries() and json.loads(w.taskfile.read_text("utf8")) == []
assert w.undoTask.isVisible()
w.undoTask.click()
assert w.entries() == [("Assignment due", False)]
w.addtask("B", True)
w.addtask("C")
w.addtask("D", True)
w.clearDone()
assert w.entries() == [("Assignment due", False), ("C", False)]
w.undoTask.click()
assert [v for v, c in w.entries()] == ["Assignment due", "B", "C", "D"]
tasks.setCurrentRow(2)
QTest.keyClick(tasks, Qt.Key_Delete)
assert json.loads(w.taskfile.read_text("utf8")) == [
    ["Assignment due", False],
    ["B", True],
    ["D", True],
]
reopened = Desk()
assert reopened.entries() == w.entries()
reopened.close()
dl = ROOT / "Downloads"
dl.mkdir()
w.scan()
(dl / "physics homework.pdf").write_bytes(b"demo")
w.scan()
w.scan()
assert len(w.inbox.state["pending"]) == 1
if hasattr(__import__("campus"), "validate"):
    import campus, datetime as dt, week

    assert w.week.cached and w.week.classes
    assert week.room("201") == "201" and week.room("经济 HL A201") == "A201"
    # Verify timetable-aware recording auto-detection & collapsible drawer
    w.goto(2)
    assert not w.recDrawer.isVisible()
    w.toggle_rec_options()
    assert w.recDrawer.isVisible()
    w.toggle_rec_options()
    assert not w.recDrawer.isVisible()
    w.course.setText("物理 HL（调休）")
    assert w.active_course_name() == "物理 HL（调休）"
    w.course.clear()
    assert (
        campus.validate("webcal://demo.managebac.cn/student/events/token/demo")
        == "https://demo.managebac.cn/student/events/token/demo"
    )
    assert (
        campus.parse("BEGIN:VEVENT\nDTSTART:20300112\nSUMMARY:Demo\nEND:VEVENT")[0][1]
        == "Demo"
    )
    try:
        campus.validate("https://example.invalid/student/events/token/demo")
    except ValueError:
        pass
    else:
        raise AssertionError()
w.close()
print("OK")
