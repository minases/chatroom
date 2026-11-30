"""GUI 冒烟测试：在无显示器环境下用 Qt offscreen 平台验证界面可构建。

需要 PySide6；未安装时整个模块跳过，保证纯终端环境仍能跑其余测试。
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    from PySide6.QtWidgets import QApplication

    from gui.backend import ChatBackend
    from gui.downloads import DownloadManager
    from gui.login_view import LoginView
    from gui.main_window import ChatWindow
    from gui.start_view import StartView
    from gui.theme import apply_theme

    HAS_QT = True
    IMPORT_ERROR = ""
except Exception as exc:  # noqa: BLE001 - 缺少依赖时跳过
    HAS_QT = False
    IMPORT_ERROR = str(exc)

ASSETS = ROOT / "docs" / "assets"


@unittest.skipUnless(HAS_QT, f"PySide6 不可用: {IMPORT_ERROR}")
class GuiSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])
        apply_theme(cls.app)
        ASSETS.mkdir(parents=True, exist_ok=True)

    def test_paths_layout(self) -> None:
        from gui import paths

        self.assertEqual(paths.app_root(), ROOT)
        self.assertEqual(paths.db_path().name, "chatroom.db")
        self.assertTrue(paths.schema_path().exists())

    def test_start_view(self) -> None:
        view = StartView("/tmp/data")
        self.assertEqual(view.tabs.count(), 2)
        self.assertEqual(view.server_port.value(), 9000)
        self.assertEqual(view.client_host.text(), "127.0.0.1")
        view.resize(1180, 760)
        view.show()
        self.app.processEvents()
        self.assertTrue(view.grab().save(str(ASSETS / "gui-start.png")))
        view.close()

    def test_login_view_prefill(self) -> None:
        view = LoginView()
        view.prefill("alice")
        self.assertEqual(view.username.text(), "alice")
        view.close()

    def test_chat_window_renders_and_screenshot(self) -> None:
        backend = ChatBackend()
        downloads = DownloadManager(Path(tempfile.mkdtemp()))
        window = ChatWindow(backend, downloads)
        window.set_session("alice", "小明", "lobby")
        window.set_rooms(
            [{"name": "lobby", "members": 2}, {"name": "study", "members": 1}],
            "lobby",
        )
        window.set_members(["小明", "bob"])
        window.set_files([{"file_id": 1, "name": "demo.txt", "size": 74}])
        window.append_message(
            {
                "sender": "bob",
                "content": "你好，这是中文消息",
                "ts": "2026-11-30T22:00:00Z",
                "msg_id": 1,
            }
        )
        window.append_system({"content": "小明 进入了房间"})
        window.show()
        self.app.processEvents()
        self.assertTrue(window.grab().save(str(ASSETS / "gui-chat.png")))
        self.assertIn("ChatRoom", window.windowTitle())
        window.close()
        backend.close()

    def test_private_dialog_message(self) -> None:
        from gui.main_window import PrivateChatDialog

        dialog = PrivateChatDialog("bob")
        dialog.append("bob：你好", "#D63384")
        self.assertIn("你好", dialog.messages.toPlainText())
        dialog.close()


if __name__ == "__main__":
    unittest.main()
