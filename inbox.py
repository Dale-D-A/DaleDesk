from pathlib import Path
import os, hashlib, json, re


def downloads():
    import winreg

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
        ) as k:
            return Path(
                os.path.expandvars(
                    winreg.QueryValueEx(k, "{374DE290-123F-4565-9164-39C4925E467B}")[0]
                )
            )
    except OSError:
        return Path.home() / "Downloads"


def match(p, rules):
    if (
        p.suffix.lower()
        not in ".doc .docx .pdf .ppt .pptx .xlsx .xls .txt .md .pages .csv .cmbl .py .jpg .jpeg .png .zip .mp3 .wav .mp4 .m4a .rtf .heic .epub .ggb .odt".split()
    ):
        return
    name = p.stem.replace("_", " ")
    custom = {
        "数学": r"\b(maa|maths?|trigonometry|calculus|algebra|math aa)\b|数学",
        "经济": r"\b(econ|economics|micro|macro|oligopoly|elasticity|gdp|inflation)\b|经济",
        "物理": r"\b(phy|mechanics|waves|kinematics|emf)\b|内阻|电动势",
        "英语": r"\b(EB|ielts|toefl)\b",
        "哲学": r"\b(phi|ethics)\b",
        "文学": r"\blit\b",
        "计算机": r"\b(python|OOP|algorithms?)\b",
    }
    found = [
        k
        for k, v in rules.items()
        if re.search(v if k != "数学" else custom[k], name + p.suffix, re.I)
        or re.search(custom.get(k, "(?!)"), name, re.I)
    ]
    if len(found) == 1:
        return found[0]
    if found or re.search(
        r"\b(ib|hl|sl|ia|g11|ibdp|worksheet|syllabus|homework|handout|rubric|markscheme|managebac|exam|quiz|assignment|revision)\b|试卷|期末|作业|讲义|复习|课表|练习|实验报告",
        name,
        re.I,
    ):
        return "待确认"


def stamp(p):
    st = p.stat()
    return hashlib.sha256(
        f"{p.name.lower()}|{st.st_size}|{st.st_mtime_ns}|{st.st_ctime_ns}".encode()
    ).hexdigest()


class Inbox:
    def __init__(self, root, path, rules):
        self.file = root / "下载检测.json"
        self.path = path
        self.rules = rules
        self.stable = {}
        self.state = (
            json.loads(self.file.read_text(encoding="utf8"))
            if self.file.exists()
            else None
        )

    def scan(self):
        current = {}
        pending = {}
        hits = []
        with os.scandir(self.path) as files:
            for f in files:
                if f.name.startswith(("~", ".")) or not f.is_file(
                    follow_symlinks=False
                ):
                    continue
                p = Path(f.path)
                group = match(p, self.rules)
                if not group:
                    continue
                try:
                    if not f.stat().st_size:
                        continue
                    key = stamp(p)
                except OSError:
                    continue
                if self.state is None or key in self.state["seen"]:
                    current[key] = True
                    continue
                item = self.state["pending"].get(key)
                if item:
                    pending[key] = item
                elif key in self.stable:
                    pending[key] = [p.name, group]
                    hits.append(p.name)
                else:
                    self.stable[key] = True
        state = {"pending": pending, "seen": current}
        if state != self.state:
            self.state = state
            self.save()
        return hits

    def save(self):
        temp = self.file.with_suffix(".tmp")
        temp.write_text(json.dumps(self.state, ensure_ascii=False), encoding="utf8")
        temp.replace(self.file)

    def dismiss(self, keys):
        for k in keys:
            self.state["pending"].pop(k, None)
            self.state["seen"][k] = True
        self.save()
