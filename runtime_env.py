"""标准输出环境适配。

两个必须处理的场景：
1. Windows 管道/控制台默认使用 cp1252 或 cp936，打印中文会抛 UnicodeEncodeError。
2. PyInstaller ``--windowed`` 下 ``sys.stdout`` / ``sys.stderr`` 可能为 ``None``，
   直接 ``print`` 或 ``logging.basicConfig(stream=sys.stdout)`` 会失败。
"""

from __future__ import annotations

import os
import sys


def configure_stdio() -> None:
    """把标准输出/错误统一为 UTF-8；缺失时指向 devnull。"""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass
