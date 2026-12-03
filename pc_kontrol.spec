# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

project_root = Path(SPECPATH).resolve()
frontend_root = project_root / "frontend"
frontend_datas = [
    (
        str(file_path),
        str(Path("frontend") / file_path.relative_to(frontend_root).parent),
    )
    for file_path in frontend_root.rglob("*")
    if file_path.is_file()
]
hiddenimports = []
for package in ("uvicorn", "fastapi", "websockets", "mss", "simplejpeg", "pystray", "psutil"):
    hiddenimports += collect_submodules(package)
for package in ("pycaw", "comtypes", "winrt", "screen_brightness_control", "wmi"):
    hiddenimports += collect_submodules(package)
desktop_binaries = collect_dynamic_libs("winrt")
desktop_datas = collect_data_files("winrt", includes=["**/*.pywinrt"])
hiddenimports += [
    "winrt.windows.foundation", "winrt.windows.foundation.collections",
    "winrt.windows.media", "winrt.windows.media.control", "winrt.windows.storage.streams",
]
hiddenimports += ["PIL.Image", "PIL.ImageDraw", "uvicorn.logging", "pythoncom", "pywintypes"]

analysis = Analysis(
    [str(project_root / "backend" / "tray_app.py")],
    pathex=[str(project_root)],
    binaries=desktop_binaries,
    datas=frontend_datas + desktop_datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(analysis.pure)

exe = EXE(
    pyz,
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    [],
    name="PCKontrolMerkezi",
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
)
