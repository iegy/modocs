"""Exercise disposal acknowledgements and vetoes with the packaged controller."""
import ctypes
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock

sys.path.insert(0, sys.argv.pop(1))
from editor import Editor
from com.sun.star.lang import DisposedException
from com.sun.star.util import CloseVetoException


class FrameCloseTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "1"
        self.folder.mkdir()
        self.doc = Mock()
        self.doc.isModified.return_value = True
        self.frame = Mock()
        self.frame.close.side_effect = DisposedException()
        self.editor = Editor.__new__(Editor)
        self.editor.desktop = Mock()
        self.frames = self.editor.desktop.getFrames.return_value
        self.frames.getCount.return_value = 0
        self.track_window(0)

    def track_window(self, hwnd):
        self.editor.tabs = {1: (self.doc, self.frame, Mock(), ".docx", self.folder, hwnd)}

    def close(self):
        return self.editor.dispatch({"cmd": "close", "tab": 1})

    def check_refused(self, error):
        with self.assertRaises(error):
            self.close()
        self.assertIn(1, self.editor.tabs)
        self.assertTrue(self.folder.is_dir())
        self.doc.setModified.assert_called_with(True)
        self.doc.removeModifyListener.assert_not_called()

    def test_disposed_frame_absent_from_desktop_and_windows(self):
        self.assertEqual(self.close(), {})
        self.frame.close.assert_called_once_with(False)
        self.assertNotIn(1, self.editor.tabs)
        self.assertFalse(self.folder.exists())

    def test_registered_frame(self):
        self.frames.getCount.return_value = 1
        self.frames.getByIndex.return_value = self.frame
        self.check_refused(DisposedException)

    def test_native_window_still_exists(self):
        user32 = ctypes.windll.user32
        user32.GetDesktopWindow.restype = ctypes.c_void_p
        hwnd = user32.GetDesktopWindow()
        self.assertTrue(user32.IsWindow(ctypes.c_void_p(hwnd)))
        self.track_window(hwnd)
        self.check_refused(DisposedException)

    def test_disconnected_desktop(self):
        self.editor.desktop.getFrames.side_effect = DisposedException()
        self.check_refused(DisposedException)

    def test_veto_keeps_tab_modified(self):
        self.frame.close.side_effect = CloseVetoException()
        self.check_refused(CloseVetoException)
        self.editor.desktop.getFrames.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
