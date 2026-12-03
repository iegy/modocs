"""File safety boundaries used by the interactive Windows shell."""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src/windows/shell"), str(ROOT / "src/foundation")]
from session_files import save_copy, snapshot


class ShellFilesTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.session = self.directory / "tab"
        self.session.mkdir()
        self.original = self.directory / "أصل.docx"
        shutil.copyfile(ROOT / "tests/fixtures/windows-engine/writer.docx", self.original)

    def test_independent_editable_snapshot(self):
        before = self.original.read_bytes()
        working = snapshot(self.original, self.session)
        self.assertEqual(working.read_bytes(), before)
        working.write_bytes(b"private edit")
        self.assertEqual(self.original.read_bytes(), before)

    def test_publication_conflict_preserves_winner_and_cleans_staging(self):
        target = self.directory / "نسخة.docx"
        def write(staged):
            shutil.copyfile(self.original, staged)
            target.write_bytes(b"winner")
        with self.assertRaises(FileExistsError):
            save_copy(target, ".docx", write)
        self.assertEqual(target.read_bytes(), b"winner")
        self.assertFalse(list(self.directory.glob(".modocs-save-*")))

    def test_empty_utf8_document_round_trip(self):
        source = self.directory / "empty.txt"
        source.touch()
        working = snapshot(source, self.session)
        target = self.directory / "copy.txt"
        save_copy(target, ".txt", lambda output: shutil.copyfile(working, output))
        self.assertEqual(target.read_bytes(), b"")

    def test_partial_save_is_discarded(self):
        target = self.directory / "copy.docx"
        def fail(staged):
            staged.write_bytes(b"partial")
            raise OSError("Interrupted")
        with self.assertRaises(OSError):
            save_copy(target, ".docx", fail)
        self.assertFalse(target.exists())
        self.assertFalse(list(self.directory.glob(".modocs-save-*")))
