import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


CHECK = Path(__file__).resolve().parents[1] / "tools" / "check_android_host_tools.py"


class AndroidHostToolsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.engine = Path(temp.name)
        self.target = self.engine / "workdir"
        self.target_install = self.engine / "instdir"
        self.native = self.engine / "workdir_for_build"
        self.native_install = self.engine / "instdir_for_build"
        (self.engine / "config_build.mk").write_text(
            f"export OS=LINUX\nexport CROSS_COMPILING=\n"
            f"export INSTROOT={self.native_install}\nexport WORKDIR={self.native}\nexport INSTDIR={self.native_install}\n",
            encoding="utf-8",
        )

    def host_config(self, lookup, install):
        (self.engine / "config_host.mk").write_text(
            f"export OS=ANDROID\nexport CPUNAME=AARCH64\nexport CROSS_COMPILING=TRUE\n"
            f"export WORKDIR={self.target}\nexport WORKDIR_FOR_BUILD={lookup}\n"
            f"export INSTROOT={self.target_install}\nexport INSTROOT_FOR_BUILD={install}\n"
            f"export INSTDIR={self.target_install}\nexport INSTDIR_FOR_BUILD={install}\n",
            encoding="utf-8",
        )

    def run_check(self, *args):
        return subprocess.run(
            [sys.executable, str(CHECK), str(self.engine), *args],
            capture_output=True, text=True, check=False,
        )

    def test_rejects_archived_target_directory_bindings(self):
        self.host_config(self.target, self.target_install)
        result = self.run_check("--config-only")
        self.assertEqual(result.returncode, 1)
        self.assertIn("WORKDIR: target configuration", result.stderr)
        self.assertIn("INSTDIR: target configuration", result.stderr)

    def test_config_only_does_not_require_built_tools(self):
        self.host_config(self.native, self.native_install)
        result = self.run_check("--config-only")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_repairs_only_known_generated_lookups_and_can_be_repeated(self):
        self.host_config(self.target, self.target_install)
        config = self.engine / "config_host.mk"
        build = (self.engine / "config_build.mk").read_bytes()
        for _ in range(2):
            result = self.run_check("--config-only", "--repair-known-paths")
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"export INSTROOT_FOR_BUILD={self.native_install}\n", config.read_text())
        self.assertIn(f"export WORKDIR={self.target}\n", config.read_text())
        self.assertEqual((self.engine / "config_build.mk").read_bytes(), build)
        self.assertEqual(self.run_check("--config-only").returncode, 0)

    def test_rejects_unexpected_layout_without_partial_edit(self):
        self.host_config(self.target, self.engine / "other")
        config = self.engine / "config_host.mk"
        before = config.read_bytes()
        result = self.run_check("--config-only", "--repair-known-paths")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(config.read_bytes(), before)

    def test_requires_executable_native_tools(self):
        self.host_config(self.native, self.native_install)
        binaries = self.native / "LinkTarget" / "Executable"
        binaries.mkdir(parents=True)
        for name in ("concat-deps", "svidl", "unoidl-write"):
            (binaries / name).touch()
            (binaries / name).chmod(0o755)

        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stderr)

        (binaries / "svidl").chmod(0o644)
        (binaries / "unoidl-write").unlink()
        result = self.run_check()
        self.assertEqual(result.returncode, 1)
        self.assertIn("svidl", result.stderr)
        self.assertIn("unoidl-write", result.stderr)


if __name__ == "__main__":
    unittest.main()
