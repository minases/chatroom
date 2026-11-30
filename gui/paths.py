"""运行路径定位：兼容源码运行与 PyInstaller 单文件/单目录模式。

约束（D-021）：
- 持久数据（数据库、上传、下载、日志）必须位于 EXE 同级 ``data/``，
  不能写入 PyInstaller 的临时解压目录。
- 只读资源（schema.sql、图标）在冻结后从 ``sys._MEIPASS`` 读取。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "ChatRoom"


def is_frozen() -> bool:
    """是否运行在 PyInstaller 等冻结环境中。"""
    return bool(getattr(sys, "frozen", False))


def app_root() -> Path:
    """程序所在目录：冻结时为 EXE 所在目录，源码时为项目根目录。"""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def _resource_root() -> Path:
    """只读资源根目录：冻结时优先 _MEIPASS。"""
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        path = Path(bundle)
        if path.exists():
            return path
    return app_root()


def resource_path(name: str) -> Path:
    """定位打包进程序的只读资源。"""
    return _resource_root() / name


def _ensure(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def data_dir() -> Path:
    """持久数据目录：EXE 同级 ``data/``。"""
    return _ensure(app_root() / "data")


def db_path() -> Path:
    return data_dir() / "chatroom.db"


def uploads_dir() -> Path:
    return _ensure(data_dir() / "uploads")


def downloads_dir() -> Path:
    return _ensure(data_dir() / "downloads")


def logs_dir() -> Path:
    return _ensure(data_dir() / "logs")


def schema_path() -> Path:
    return resource_path("schema.sql")


def ensure_data_layout() -> None:
    """首次启动时创建数据目录结构。"""
    data_dir()
    uploads_dir()
    downloads_dir()
    logs_dir()


def open_path(path: Path) -> None:
    """用系统默认程序打开目录或文件（跨平台）。"""
    target = str(path)
    if sys.platform.startswith("win"):
        os.startfile(target)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        os.system(f'open "{target}"')
    else:
        os.system(f'xdg-open "{target}"')
