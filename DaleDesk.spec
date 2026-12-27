from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = [
    ("art", "art"),
    ("sample.json", "."),
    ("checkmark.svg", "."),
    ("chevron.svg", "."),
    ("LICENSE", "."),
]
datas += collect_data_files("faster_whisper")
hidden = collect_submodules("keyring.backends") + [
    "PyQt5.QtMultimedia",
    "keyring.backends.macOS",
]
a = Analysis(["desk.py"], datas=datas, hiddenimports=hidden)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="DaleDesk", console=False)
coll = COLLECT(exe, a.binaries, a.datas, name="DaleDesk")
app = BUNDLE(
    coll,
    name="DaleDesk.app",
    bundle_identifier="io.github.dale-d-a.daledesk",
    info_plist={
        "NSMicrophoneUsageDescription": "仅在你点击开始录音时记录课堂音频。",
        "NSDownloadsFolderUsageDescription": "识别新下载的学习文件并提供归档建议。",
        "CFBundleShortVersionString": "0.1.0",
    },
)
