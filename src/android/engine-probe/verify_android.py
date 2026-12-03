"""Inspect the synthetic files produced by the Android engine proof."""
import argparse
import json
from pathlib import Path
import sys
from zipfile import ZipFile

# R02 already verifies the spreadsheet cell style and formula, slide count,
# and decoded image pixels through OOXML relationships on any host.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "windows" / "engine-probe"))
from verify import NAMES, NS, check_images, digest, pixels, require, texts, verify_calc, verify_impress, xml


def verify_writer(path, images):
    with ZipFile(path) as bundle:
        part = "word/document.xml"
        doc = xml(bundle, part)
        paragraphs = doc.findall("./w:body/w:p", NS)
        english, arabic = ["".join(texts(p, ".//w:t")) for p in paragraphs[:2]]
        require(english == "Edited offline on Android", "Incorrect English paragraph")
        require(arabic == "تم تعديل هذا المستند دون إنترنت", "Incorrect Arabic paragraph")
        bidi = paragraphs[1].find("./w:pPr/w:bidi", NS)
        require(bidi is not None and bidi.get(f"{{{NS['w']}}}val", "1") not in ("0", "off", "false"),
                "Arabic paragraph lost RTL direction")
        cells = doc.findall("./w:body/w:tbl/w:tr/w:tc", NS)
        require(["".join(texts(cell, ".//w:t")) for cell in cells] == ["Edited table entry", "Keep this cell"],
                "Wrong table contents")
        check_images(bundle, part, doc, images)


def verify(fixtures, evidence):
    original = {name: digest(fixtures / name) for name in NAMES}
    for name in NAMES:
        require(digest(evidence / "fixtures" / name) == original[name], f"Android input changed: {name}")
    images = [pixels(fixtures / name) for name in ("original.png", "added.png")]
    results = {}
    for stage in ("documents", "reopened"):
        directory = evidence / stage
        verify_writer(directory / "writer.docx", images)
        verify_calc(directory / "calc.xlsx")
        verify_impress(directory / "impress.pptx", images)
        results[stage] = {name: digest(directory / name) for name in NAMES[:3]}
    print(json.dumps({"inputs": original, **results}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixtures", type=Path)
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args()
    verify(args.fixtures, args.evidence)
