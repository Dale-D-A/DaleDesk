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
assert not w.mail_data
with patch.object(w, "load_box") as read:
    w.poll_mail()
    read.assert_not_called()
w.mail_data = {
    "学校邮箱": [("校车通知", "Teacher", ""), ("活动报名限时优惠", "shop", "")],
    "163 邮箱": [("验证码 123456", "service", ""), ("新品广告", "store", "")],
    "Gmail": [
        ("Hello", "Club", ""),
        ("Assignment due", "Teacher", ""),
        ("Registration", "offers", "50% off"),
    ],
}


def check_mail():
    status, listing, select, buttons = w.mail_widgets
    assert listing.count() == 1 and "校车" in listing.item(0).text()
    select.setCurrentIndex(1)
    assert listing.count() == 1 and "验证码" in listing.item(0).text()
    listing.itemDoubleClicked.emit(listing.item(0))
    assert not w.entries()
    select.setCurrentIndex(2)
    assert listing.count() == 1 and "Assignment" in listing.item(0).text()
    listing.itemDoubleClicked.emit(listing.item(0))
    QApplication.activeModalWidget().accept()


QTimer.singleShot(30, check_mail)
w.mail_window()
assert w.entries()[0][0] == "Assignment due"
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
