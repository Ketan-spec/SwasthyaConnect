# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller Spec for SwasthyaConnect
Supports building standalone executables on macOS (.app / binary) and Windows (.exe).
Set PYINSTALLER_ONEFILE=1 to bundle everything into a single standalone .exe file.
Usage:
  pyinstaller --clean SwasthyaConnect.spec
"""

import os
import sys
from PyInstaller.utils.hooks import collect_all

block_cipher = None
ROOT_DIR = os.path.abspath(".")
ONEFILE = os.environ.get("PYINSTALLER_ONEFILE", "0") == "1"

datas = []
optional_datas = [
    (os.path.join(ROOT_DIR, "data", "swasthya_v1.db"), "data"),
    (os.path.join(ROOT_DIR, "updated_indian_medicine_data.csv"), "."),
    (os.path.join(ROOT_DIR, "medibrief", "fonts"), os.path.join("medibrief", "fonts")),
    (os.path.join(ROOT_DIR, "src", "assets"), os.path.join("src", "assets")),
]
for src_path, dest_path in optional_datas:
    if os.path.exists(src_path):
        datas.append((src_path, dest_path))

binaries = []
hiddenimports = [
    "PyQt6.QtCore",
    "PyQt6.QtGui",
    "PyQt6.QtWidgets",
    "pyqtgraph",
    "fitz",
    "reportlab",
    "reportlab.graphics.barcode",
    "pytesseract",
    "PIL",
    "cv2",
    "matplotlib.backends.backend_qtagg",
    "sqlite3",
    "json",
    "hashlib",
    "transformers",
    "sentencepiece",
    "easyocr",
    "src.ui.dashboards.asha_dashboard",
    "src.ui.dashboards.patient_dashboard",
    "src.ui.dashboards.doctor_dashboard",
    "src.ui.dashboards.hospital_dashboard",
    "src.ui.dashboards.govt_dashboard",
]

# Collect PyQt6 / pyqtgraph / reportlab data & binaries cleanly
for pkg in ("PyQt6", "pyqtgraph", "reportlab"):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

a = Analysis(
    [os.path.join(ROOT_DIR, "src", "main.py")],
    pathex=[ROOT_DIR],
    binaries=binaries,
    datas=datas,
    hiddenimports=list(set(hiddenimports)),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

if ONEFILE:
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.zipfiles,
        a.datas,
        [],
        name="SwasthyaConnect",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        upx_exclude=[],
        runtime_tmpdir=None,
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
    )
else:
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name="SwasthyaConnect",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=True,
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
    )

    coll = COLLECT(
        exe,
        a.binaries,
        a.zipfiles,
        a.datas,
        strip=False,
        upx=False,
        upx_exclude=[],
        name="SwasthyaConnect",
    )

    # macOS .app Bundle
    if sys.platform == "darwin":
        app = BUNDLE(
            coll,
            name="SwasthyaConnect.app",
            icon=None,
            bundle_identifier="com.swasthyaconnect.app",
            info_plist={
                "NSHighResolutionCapable": True,
                "CFBundleShortVersionString": "1.0.0",
            },
        )
