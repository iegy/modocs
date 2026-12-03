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
            f"export WORKDIR={self.native}\nexport INSTDIR={self.native_install}\n",
            encoding="utf-8",
        )

    def host_config(self, lookup, install):
        (self.engine / "config_host.mk").write_text(
            f"export OS=ANDROID\nexport CPUNAME=AARCH64\nexport CROSS_COMPILING=TRUE\n"
            f"export WORKDIR={self.target}\nexport WORKDIR_FOR_BUILD={lookup}\n"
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
