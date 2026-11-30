# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 单文件构建配置（Windows x64）。

- onefile + windowed：用户双击一个 ChatRoom.exe 即可运行。
- schema.sql 作为只读资源打包，运行时由 gui.paths.schema_path() 定位。
- 持久数据不进入包内，由 gui.paths.data_dir() 定位到 EXE 同级 data/。
"""

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

# spec 由 PyInstaller 执行，当前工作目录不一定是项目根；
# SPECPATH 指向本文件所在目录（packaging/），其父目录即项目根。
ROOT = Path(SPECPATH).resolve().parent

a = Analysis(
    [str(ROOT / "gui" / "app.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[(str(ROOT / "schema.sql"), ".")],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tests", "unittest"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="ChatRoom",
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
