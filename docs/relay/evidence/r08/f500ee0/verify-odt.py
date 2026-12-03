"""Independently inspect the saved documents and live PDFs from both Windows packages."""
import sys
import unicodedata
from pathlib import Path
from subprocess import check_output
from xml.etree import ElementTree as XML
from zipfile import ZipFile

text = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
style = "{urn:oasis:names:tc:opendocument:xmlns:style:1.0}"
office = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"


def verify(folder):
    with ZipFile(folder / "writer-edited.odt") as archive:
        content = XML.fromstring(archive.read("content.xml"))
        styles = XML.fromstring(archive.read("styles.xml"))
    body = content.find(f".//{office}text")
    changes = body.find(f"{text}tracked-changes")
    assert changes is not None and changes.find(f".//{text}insertion") is not None
    body.remove(changes)
    plain = " ".join("".join(p.itertext()) for p in body.findall(f"{text}p"))
    assert any(prop.get(f"{style}writing-mode") == "rl-tb" and
               prop.get(f"{style}print-orientation") == "landscape"
               for prop in styles.findall(f".//{style}page-layout-properties"))
    for expected in ("Mo Writer 2026", "مراجعة نهائية", "العربية", "مراجعة مقبولة"):
        assert expected in plain, repr(plain)
    for rejected in ("مراجعة ثانية", "العرببية", "مراجعة مرفوضة"):
        assert rejected not in plain, repr(plain)
    raw = check_output(["pdftotext", "-raw", folder / "writer-ar.pdf", "-"], text=True)
    logical_words = "".join(ch for ch in raw if unicodedata.category(ch) != "Cf")
    for expected in ("Mo Writer 2026", "نهائية", "العربية", "مقبولة"):
        assert expected in logical_words, repr(logical_words)
    print("PASS", folder.parent.name, "RTL landscape, exact Arabic revisions, spelling and live PDF markers")


if __name__ == "__main__":
    archive = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "desktop"
    for distribution in ("installed", "portable"):
        verify(archive / f"writer-{distribution}" / "writer-odt")
