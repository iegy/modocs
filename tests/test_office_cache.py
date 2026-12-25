import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/windows/shell"))
from stage_office_cache import drop_help  # noqa: E402

MANIFEST = '''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE manifest:manifest PUBLIC "-//OpenOffice.org//DTD Manifest 1.0//EN" "Manifest.dtd">
<manifest:manifest xmlns:manifest="http://openoffice.org/2001/manifest">
    <manifest:file-entry manifest:media-type="application/vnd.sun.star.configuration-data" manifest:full-path="dictionaries.xcu"/>
    <manifest:file-entry manifest:media-type="application/vnd.sun.star.help"
                         manifest:full-path="help"/>
    <manifest:file-entry manifest:full-path="description/desc.txt" manifest:media-type="application/vnd.sun.star.package-bundle-description"/>
</manifest:manifest>
'''


class DropHelp(unittest.TestCase):
    def test_only_the_help_entry_and_folder_go(self):
        with TemporaryDirectory() as folder:
            for name, manifest in (("dict-hu", MANIFEST), ("dict-ar", MANIFEST.replace("vnd.sun.star.help", "vnd.sun.star.other"))):
                (Path(folder) / name / "META-INF").mkdir(parents=True)
                (Path(folder) / name / "META-INF/manifest.xml").write_text(manifest, encoding="utf-8")
                (Path(folder) / name / "help/en").mkdir(parents=True)
            drop_help(Path(folder))
            read = lambda name: [e.get("{http://openoffice.org/2001/manifest}full-path") for e in ElementTree.parse(Path(folder) / name / "META-INF/manifest.xml").getroot()]
            self.assertEqual(read("dict-hu"), ["dictionaries.xcu", "description/desc.txt"])
            self.assertFalse((Path(folder) / "dict-hu/help").exists())
            self.assertEqual(len(read("dict-ar")), 3)
            self.assertTrue((Path(folder) / "dict-ar/help").exists())


if __name__ == "__main__":
    unittest.main()
