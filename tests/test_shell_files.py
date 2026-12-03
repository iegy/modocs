"""File safety boundaries used by the interactive Windows shell."""
from pathlib import Path
import hashlib
import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src/windows/shell"), str(ROOT / "src/foundation")]
from session_files import save_copy, snapshot
from office_input import ActiveContentError, check_package
from zipfile import ZipFile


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

    def test_ownership_digest_survives_immediate_external_replacement(self):
        target = self.directory / "published.txt"
        operation = "rename" if os.name == "nt" else "link"
        publish = getattr(os, operation)

        def publish_then_replace(staged, destination):
            publish(staged, destination)
            external = self.directory / "external.txt"
            external.write_bytes(b"external")
            os.replace(external, destination)

        with patch("session_files.os." + operation, side_effect=publish_then_replace):
            digest = save_copy(target, ".txt", lambda path: path.write_bytes(b"ours"), track_digest=True)
        self.assertEqual(digest, hashlib.sha256(b"ours").hexdigest())
        self.assertEqual(target.read_bytes(), b"external")

    def test_empty_utf8_document_round_trip(self):
        source = self.directory / "empty.txt"
        source.touch()
        working = snapshot(source, self.session)
        target = self.directory / "copy.txt"
        save_copy(target, ".txt", lambda output: shutil.copyfile(working, output))
        self.assertEqual(target.read_bytes(), b"")

    def test_active_content_declaration_is_refused_without_modifying_source(self):
        source = self.directory / "declared.docx"
        with ZipFile(source, "w") as package:
            package.writestr("[Content_Types].xml", '<Types><Default ContentType="application/vnd.ms-office.vbaProject"/></Types>')
            package.writestr("word/document.xml", "<document/>")
        before = source.read_bytes()
        with self.assertRaises(ActiveContentError):
            check_package(source)
        self.assertEqual(source.read_bytes(), before)

    def test_partial_pdf_is_discarded(self):
        target = self.directory / "export.pdf"
        with self.assertRaises(ValueError):
            save_copy(target, ".pdf", lambda staged: staged.write_bytes(b"%PDF-1.7 incomplete"))
        self.assertFalse(target.exists())
        self.assertFalse(list(self.directory.glob(".modocs-save-*")))

    def test_partial_save_is_discarded(self):
        target = self.directory / "copy.docx"
        def fail(staged):
            staged.write_bytes(b"partial")
            raise OSError("Interrupted")
        with self.assertRaises(OSError):
            save_copy(target, ".docx", fail)
        self.assertFalse(target.exists())
        self.assertFalse(list(self.directory.glob(".modocs-save-*")))
