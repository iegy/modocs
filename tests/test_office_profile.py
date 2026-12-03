import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


path = Path(__file__).resolve().parents[1] / "src/windows/shell/office_profile.py"
spec = importlib.util.spec_from_file_location("office_profile", path)
office_profile = importlib.util.module_from_spec(spec)
spec.loader.exec_module(office_profile)


class OfficeProfileTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.program = root / "runtime" / "program"
        self.program.mkdir(parents=True)
        self.session = root / "private-session"
        self.session.mkdir()
        controller = root / "controller"
        self.seed = controller / "office-cache"
        (self.seed / "bundled").mkdir(parents=True)
        (self.seed / "version.ini").write_bytes(b"pinned version")
        (self.program / "version.ini").write_bytes(b"pinned version")
        (self.seed / "buildid").write_bytes(b"build ID")
        (self.seed / "bundled" / "cache.xml").write_bytes(b"built-in extension metadata")
        source = patch.object(office_profile, "__file__", str(controller / "office_profile.pyc"))
        source.start()
        self.addCleanup(source.stop)

    def test_copies_only_the_matching_bundled_registration(self):
        (self.seed / "registrymodifications.xcu").write_bytes(b"preferences")
        (self.seed / "user").mkdir()
        profile = office_profile.prepare_profile(self.program, self.session)
        extensions = profile / "user" / "extensions"
        self.assertEqual((self.seed / "buildid").read_bytes(), (extensions / "buildid").read_bytes())
        copied_cache = extensions / "bundled" / "cache.xml"
        self.assertEqual(b"built-in extension metadata", copied_cache.read_bytes())
        self.assertEqual({"buildid", "bundled"}, {entry.name for entry in extensions.iterdir()})
        self.assertEqual(["user"], [entry.name for entry in profile.iterdir()])
        copied_cache.write_bytes(b"updated private cache")
        self.assertEqual(b"built-in extension metadata", (self.seed / "bundled" / "cache.xml").read_bytes())

    def test_mismatched_or_incomplete_seed_leaves_the_profile_uninitialized(self):
        version = self.program / "version.ini"
        version.write_bytes(b"other engine build")
        profile = office_profile.prepare_profile(self.program, self.session)
        self.assertFalse(profile.exists())
        version.write_bytes(b"pinned version")
        (self.seed / "buildid").unlink()
        self.assertEqual(profile, office_profile.prepare_profile(self.program, self.session))
        self.assertEqual([], list(self.session.iterdir()))
