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
    "keyring.backends.Windows",
]
a = Analysis(["desk.py"], datas=datas, hiddenimports=hidden)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="DaleDesk", console=False)
coll = COLLECT(exe, a.binaries, a.datas, name="DaleDesk")
