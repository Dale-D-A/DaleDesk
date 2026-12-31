from PyInstaller.utils.hooks import collect_submodules
import subprocess, sys
from pathlib import Path

datas = [
    ("art", "art"),
    ("sample.json", "."),
    ("checkmark.svg", "."),
    ("chevron.svg", "."),
    ("LICENSE", "."),
]

hidden = collect_submodules("keyring.backends") + [
    "PyQt5.QtMultimedia",
    "keyring.backends.Windows",
]
a = Analysis(
    ["desk.py"],
    datas=datas,
    hiddenimports=hidden,
    excludes=["faster_whisper", "onnxruntime", "ctranslate2", "av", "numpy"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="DaleDesk", console=False)
coll = COLLECT(exe, a.binaries, a.datas, name="DaleDesk")
# Keep the native transcription stack in a separate import tree.
subprocess.run(
    [
        sys.executable,
        "-m",
        "pip",
        "install",
        "--only-binary=:all:",
        "--target",
        str(Path(DISTPATH) / "DaleDesk" / "_internal" / "speech"),
        "-r",
        "speech-requirements.txt",
    ],
    check=True,
)
