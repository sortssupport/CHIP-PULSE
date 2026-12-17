# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = []
binaries = []
hiddenimports = [
    'xml.etree.ElementTree',
    'sqlite3',
    'uvicorn.logging',
    'uvicorn.loops',
    'uvicorn.loops.auto',
    'uvicorn.protocols',
    'uvicorn.protocols.http',
    'uvicorn.protocols.http.auto',
    'uvicorn.protocols.websockets',
    'uvicorn.protocols.websockets.auto',
    'uvicorn.lifespan',
    'uvicorn.lifespan.on',
    'ci_runner',
]

COLLECT_PACKAGES = [
    'pyocd',
    'usb',
    'libusb_package',
    'cmsis_pack_manager',
    'serial',
    'aiosqlite',
    'yaml',
    'intelhex',
    'uvicorn',
    'fastapi',
    'pydantic',
    'httpx',
    'groq',
    'fitz',
    'pymupdf',
    'multipart',
    'python_multipart',
    'esptool',
    'psutil',
    'pylink',
    'requests',
    'websockets',
    'can',
]

for pkg in COLLECT_PACKAGES:
    tmp_ret = collect_all(pkg)
    datas += tmp_ret[0]
    binaries += tmp_ret[1]
    hiddenimports += tmp_ret[2]


a = Analysis(
    ['../backend/unified_backend.py'],
    pathex=['../backend'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'torch', 'torchvision', 'torchaudio', 'sklearn', 'scipy',
        'matplotlib', 'cv2', 'tensorflow', 'IPython', 'jupyter',
        'notebook', 'PyQt5', 'PyQt6', 'PySide6', 'wx',
    ],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='mcu_backend',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='mcu_backend',
)
