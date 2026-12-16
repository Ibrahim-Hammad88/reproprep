# -*- mode: python ; coding: utf-8 -*-
# Build:  python -m PyInstaller reproprep.spec   (run in this folder; needs C:\ffmpeg\bin\ffmpeg.exe)
from PyInstaller.utils.hooks import collect_all

datas = [('reproprep.ico', '.')]
binaries = [('C:/ffmpeg/bin/ffmpeg.exe', '.')]
hiddenimports = ['pystray._win32', 'watchdog.observers.read_directory_changes', 'winotify', 'PIL.ImageTk',
                 'asyncio', 'winrt.windows.applicationmodel', 'winrt.windows.applicationmodel.activation',
                 'winrt.windows.foundation', 'winrt.windows.foundation.collections']
for pkg in ('tkinterdnd2', 'pillow_heif', 'winrt'):
    d, b, h = collect_all(pkg)
    datas += d; binaries += b; hiddenimports += h

# Microsoft Store build:  set REPROPREP_STORE=1  →  a folder (dist\ReproPrep\) for the MSIX package.
# Normal build: one self-contained ReproPrep.exe.
import os
STORE = os.environ.get("REPROPREP_STORE") == "1"

a = Analysis(
    ['reproprep.py'],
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
    *([] if STORE else [a.binaries, a.datas]),
    [],
    exclude_binaries=STORE,
    name='ReproPrep',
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
    icon='reproprep.ico',
)

if STORE:
    coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='ReproPrep')
