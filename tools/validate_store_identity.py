#!/usr/bin/env python3
"""Validate an AppxManifest.xml (or a .msix/.msixupload) against packaging/store-identity.json.

Exit code 0 = identity matches exactly; non-zero = mismatch (release must be blocked).
Also derives the Package Family Name from Name+Publisher and checks it against the expected value.
"""
import base64, hashlib, json, re, sys, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

CFG = Path(__file__).resolve().parent.parent / "packaging" / "store-identity.json"
ALPHABET = "0123456789abcdefghjkmnpqrstvwxyz"  # Crockford-style base32 used for PFN hashes


def publisher_id(publisher: str) -> str:
    digest = hashlib.sha256(publisher.encode("utf-16-le")).digest()[:8]
    bits = "".join(f"{b:08b}" for b in digest) + "0"  # 64 bits -> pad to 65 = 13 * 5
    return "".join(ALPHABET[int(bits[i:i + 5], 2)] for i in range(0, 65, 5))


def package_family_name(name: str, publisher: str) -> str:
    return f"{name}_{publisher_id(publisher)}"


def load_manifest(path: Path) -> bytes:
    if path.suffix.lower() in (".msix", ".appx", ".zip"):
        with zipfile.ZipFile(path) as z:
            return z.read("AppxManifest.xml")
    if path.suffix.lower() == ".msixupload":
        with zipfile.ZipFile(path) as z:
            inner = [n for n in z.namelist() if n.lower().endswith((".msix", ".appx"))]
            if not inner:
                raise SystemExit("msixupload contains no .msix/.appx")
            import io
            with zipfile.ZipFile(io.BytesIO(z.read(inner[0]))) as zi:
                return zi.read("AppxManifest.xml")
    return path.read_bytes()


def validate(manifest_xml: bytes, cfg: dict, allow_test: bool = False) -> list:
    errors = []
    root = ET.fromstring(manifest_xml)
    ns_id = "{http://schemas.microsoft.com/appx/manifest/foundation/windows10}"
    ident = root.find(f"{ns_id}Identity")
    if ident is None:
        return ["Identity element missing"]
    if ident.get("Name") != cfg["identityName"]:
        errors.append(f"Identity/Name mismatch: {ident.get('Name')!r}")
    if ident.get("Publisher") != cfg["publisher"]:
        errors.append(f"Identity/Publisher mismatch: {ident.get('Publisher')!r}")
    ver = ident.get("Version", "")
    if not re.fullmatch(r"\d+\.\d+\.\d+\.0", ver):
        errors.append(f"Version must be four-part with final component 0 (Store rule): {ver!r}")
    props = root.find(f"{ns_id}Properties")
    pdn = props.find(f"{ns_id}PublisherDisplayName") if props is not None else None
    if pdn is None or pdn.text != cfg["publisherDisplayName"]:
        errors.append(f"PublisherDisplayName mismatch: {None if pdn is None else pdn.text!r}")
    derived = package_family_name(cfg["identityName"], cfg["publisher"])
    if derived != cfg["expectedPackageFamilyName"]:
        errors.append(f"Derived PFN {derived} != expected {cfg['expectedPackageFamilyName']}")
    if not allow_test:
        for bad in ("test", "placeholder", "example", "contoso"):
            if bad in (ident.get("Name", "") + ident.get("Publisher", "")).lower():
                errors.append(f"placeholder/test token {bad!r} in identity")
    return errors


def main(argv):
    cfg = json.loads(CFG.read_text(encoding="utf-8"))
    if len(argv) < 2:
        print("derived PFN:", package_family_name(cfg["identityName"], cfg["publisher"]))
        print("usage: validate_store_identity.py <AppxManifest.xml|.msix|.msixupload>")
        return 0
    errs = validate(load_manifest(Path(argv[1])), cfg)
    for e in errs:
        print("FAIL:", e)
    print("OK: manifest identity matches Partner Center values" if not errs else f"{len(errs)} problem(s)")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
