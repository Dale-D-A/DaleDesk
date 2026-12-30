import re, zipfile, xml.etree.ElementTree as ET
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from paths import BASE, ROOT

SOURCE = ROOT / "课表.xlsx"
CACHE = BASE / "sample.json"


def readbook(path):
    with zipfile.ZipFile(path) as z:

        def root(name):
            return ET.fromstring(z.read("xl/" + name + ".xml"))

        strings = (
            [
                "".join(t.text or "" for t in x.findall(".//{*}t"))
                for x in root("sharedStrings")
            ]
            if "xl/sharedStrings.xml" in z.namelist()
            else []
        )
        sheet = root("worksheets/sheet1")
        data = {}
        for c in sheet.findall(".//{*}c"):
            val = c.findtext("{*}v", "")
            data[c.get("r")] = (
                strings[int(val)]
                if c.get("t") == "s"
                else "".join(t.text or "" for t in c.findall(".//{*}t"))
                if c.get("t") == "inlineStr"
                else val
            ).strip()
        spans = {}
        for item in sheet.findall(".//{*}mergeCell"):
            start, end = item.get("ref").split(":")
            spans[start] = ord(end[0]) - ord(start[0]) + 1
        slots = []
        classes = []
        for i, col in enumerate("BCDEFGHIJKL"):
            start, end = re.findall(r"\d\d:\d\d", data[col + "1"])
            slots.append([start, end])
            for d in range(5):
                key = col + str(d + 2)
                raw = data.get(key, "")
                if raw and i != 5:
                    classes.append([d, i, spans.get(key, 1), raw])
        if (
            not classes
            or any(i + n > 11 for d, i, n, t in classes)
            or data["A2"] != "星期一"
        ):
            raise ValueError()
        return slots, sorted(classes)


pal = [
    ("数学", "MAA", "e9e8ff", "5447a2", "Math"),
    ("经济", "经济", "fef0d6", "8c5412", "Econ"),
    ("物理", "物理", "dceefc", "205d97", "Phy"),
    ("计算机", "计算机", "d8f3ee", "14645d", "CS"),
    ("英语 B", "英语", "ffe9d9", "984928", "EB"),
    ("哲学", "哲学", "f3e4fc", "804598", "Phi"),
    ("文学", "文学", "fce3ea", "993955", "Lit"),
    ("TOK", "TOK", "dfe4ff", "4247a7", "TOK"),
    ("体育", "体育", "e6f2cf", "477028", ""),
]


def style(t):
    for name, key, bg, ink, folder in pal:
        if key in t:
            return (
                name + (" HL" if "HL" in t else " SL" if "SL" in t else ""),
                bg,
                ink,
                folder,
            )
    return re.split(r"[\d (]", t)[0], "edf0f5", "516076", ""


def room(t):
    m = re.search(r"([A-Za-z]?\d{3})$", t)
    return m[1] if m else ""
