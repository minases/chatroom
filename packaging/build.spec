# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 单文件构建配置（Windows x64）。

- onefile + windowed：用户双击一个 ChatRoom.exe 即可运行。
- schema.sql 作为只读资源打包，运行时由 gui.paths.schema_path() 定位。
- 持久数据不进入包内，由 gui.paths.data_dir() 定位到 EXE 同级 data/。
"""

from PyInstaller.utils.hooks import collect_data_files

a = Analysis(
    ["gui/app.py"],
    pathex=["."],
    binaries=[],
    datas=[("schema.sql", ".")],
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
