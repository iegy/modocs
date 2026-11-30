import json, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import validate_store_identity as v

CFG = json.loads((Path(__file__).resolve().parent.parent / "packaging" / "store-identity.json").read_text())
TMPL = """<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10">
<Identity Name="{n}" Publisher="{p}" Version="{v}"/>
<Properties><PublisherDisplayName>{d}</PublisherDisplayName></Properties></Package>"""

def m(**o):
    a = dict(n=CFG["identityName"], p=CFG["publisher"], v="0.1.0.0", d=CFG["publisherDisplayName"]); a.update(o)
    return TMPL.format(**a).encode()

class T(unittest.TestCase):
    def test_pfn_derivation_matches_partner_center(self):
        self.assertEqual(v.package_family_name(CFG["identityName"], CFG["publisher"]), CFG["expectedPackageFamilyName"])
    def test_ok(self): self.assertEqual(v.validate(m(), CFG), [])
    def test_bad_name(self): self.assertTrue(v.validate(m(n="Foo.MoDocs"), CFG))
    def test_bad_publisher(self): self.assertTrue(v.validate(m(p="CN=Test"), CFG))
    def test_bad_display(self): self.assertTrue(v.validate(m(d="x"), CFG))
    def test_version_last_component(self): self.assertTrue(v.validate(m(v="0.1.0.1"), CFG))

if __name__ == "__main__": unittest.main()
