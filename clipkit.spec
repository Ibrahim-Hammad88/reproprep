# -*- mode: python ; coding: utf-8 -*-
# Build:  python -m PyInstaller clipkit.spec   (run in this folder; needs C:\ffmpeg\bin\ffmpeg.exe)
from PyInstaller.utils.hooks import collect_all

datas = [('clipkit.ico', '.')]
binaries = [('C:/ffmpeg/bin/ffmpeg.exe', '.')]
hiddenimports = ['pystray._win32', 'watchdog.observers.read_directory_changes', 'winotify', 'PIL.ImageTk']
for pkg in ('tkinterdnd2', 'pillow_heif'):
    d, b, h = collect_all(pkg)
    datas += d; binaries += b; hiddenimports += h

a = Analysis(
    ['clipkit.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='ClipKit',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='clipkit.ico',
)
