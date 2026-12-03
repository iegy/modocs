"""Inspect saved OOXML independently of LibreOffice and verify input digests."""

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import posixpath
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from PIL import Image


NAMES = ("writer.docx", "calc.xlsx", "impress.pptx", "original.png", "added.png")
NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def xml(bundle, name):
    return ET.fromstring(bundle.read(name))


def texts(element, query):
    return [node.text or "" for node in element.findall(query, NS)]


def pixels(stream):
    with Image.open(stream) as image:
        rgb = image.convert("RGB")
        return rgb.size, rgb.tobytes()


def check_images(bundle, document_part, root, expected):
    part = PurePosixPath(document_part)
    relationships = xml(bundle, str(part.parent / "_rels" / f"{part.name}.rels"))
    image_parts = {}
    for rel in relationships.findall("rel:Relationship", NS):
        if rel.attrib["Type"].endswith("/image") and rel.get("TargetMode") != "External":
            target = rel.attrib["Target"]
            image_parts[rel.attrib["Id"]] = (
                target.lstrip("/") if target.startswith("/")
                else posixpath.normpath(posixpath.join(str(part.parent), target))
            )
    images = []
    for blip in root.findall(".//a:blip", NS):
        ref = blip.attrib.get(f"{{{NS['r']}}}embed", "")
        require(ref in image_parts, f"{document_part} contains an image without an internal target")
        images.append(pixels(BytesIO(bundle.read(image_parts[ref]))))
    require(len(images) == len(expected) and all(item in images for item in expected),
            f"{document_part} did not retain original and inserted image pixels")


def verify_writer(path, expected_images):
    with ZipFile(path) as bundle:
        name = "word/document.xml"
        doc = xml(bundle, name)
        paragraphs = doc.findall("./w:body/w:p", NS)
        require("".join(texts(paragraphs[0], ".//w:t")) == "Edited offline on Windows",
                "Wrong DOCX English text")
        require("".join(texts(paragraphs[1], ".//w:t")) == "تم تعديل هذا المستند دون إنترنت",
                "Wrong DOCX Arabic text")
        bidi = paragraphs[1].find("./w:pPr/w:bidi", NS)
        require(bidi is not None and bidi.get(f"{{{NS['w']}}}val", "1") not in ("0", "false", "off"),
                "DOCX Arabic paragraph lost RTL direction")
        cells = doc.findall("./w:body/w:tbl/w:tr/w:tc", NS)
        require(["".join(texts(cell, ".//w:t")) for cell in cells]
                == ["Edited table entry", "Keep this cell"], "DOCX table contents")
        check_images(bundle, name, doc, expected_images)


def verify_calc(path):
    with ZipFile(path) as bundle:
        workbook = xml(bundle, "xl/workbook.xml")
        require(workbook.find("./s:sheets/s:sheet", NS).get("name") == "Fixtures", "XLSX sheet name")
        sheet = xml(bundle, "xl/worksheets/sheet1.xml")
        cells = {cell.attrib["r"]: cell for cell in sheet.findall(".//s:c", NS)}
        label = cells["A1"]
        if label.get("t") == "s":
            shared = xml(bundle, "xl/sharedStrings.xml").findall("s:si", NS)
            label_text = "".join(texts(shared[int(label.findtext("s:v", namespaces=NS))], ".//s:t"))
        else:
            label_text = "".join(texts(label, ".//s:t"))
        require(label_text == "Keep this sheet label", "XLSX unchanged label")
        for ref, expected in (("A2", 7), ("B2", 6)):
            require(float(cells[ref].findtext("s:v", namespaces=NS)) == expected, f"XLSX {ref}")
        edited = cells["C2"]
        require(edited.findtext("s:f", namespaces=NS) == "A2*B2", "XLSX serialized formula")
        require(float(edited.findtext("s:v", namespaces=NS)) == 42, "XLSX cached formula result")

        style = xml(bundle, "xl/styles.xml")
        xf = style.findall("./s:cellXfs/s:xf", NS)[int(edited.attrib["s"])]
        font = style.findall("./s:fonts/s:font", NS)[int(xf.attrib["fontId"])]
        bold = font.find("./s:b", NS)
        require(bold is not None and bold.get("val", "1") not in ("0", "false"), "XLSX bold")
        fill = style.findall("./s:fills/s:fill", NS)[int(xf.attrib["fillId"])]
        pattern = fill.find("./s:patternFill", NS)
        require(pattern.get("patternType") == "solid", "XLSX fill pattern")
        foreground = pattern.find("./s:fgColor", NS)
        require(foreground.get("rgb", "").upper().endswith("FCE8B2"), "XLSX fill color")


def verify_impress(path, expected_images):
    with ZipFile(path) as bundle:
        deck = xml(bundle, "ppt/presentation.xml")
        require(len(deck.findall("./p:sldIdLst/p:sldId", NS)) == 1, "PPTX slide count")
        name = "ppt/slides/slide1.xml"
        slide = xml(bundle, name)
        require("Edited slide offline" in texts(slide, ".//a:t"), "PPTX edited text")
        check_images(bundle, name, slide, expected_images)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixtures", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--outputs", type=Path)
    args = parser.parse_args()
    inputs = {name: digest(args.fixtures / name) for name in NAMES}
    if args.outputs is None:
        with args.manifest.open("x", encoding="utf-8") as file:
            json.dump(inputs, file, indent=2)
        return

    require(inputs == json.loads(args.manifest.read_text(encoding="utf-8")), "Input digests changed")
    images = [pixels(args.fixtures / name) for name in ("original.png", "added.png")]
    verify_writer(args.outputs / "writer.docx", images)
    verify_calc(args.outputs / "calc.xlsx")
    verify_impress(args.outputs / "impress.pptx", images)
    print("Independent OOXML verification passed. All five fixture SHA-256 digests unchanged.")
    for name in NAMES[:3]:
        print(f"SHA-256 {name} {digest(args.outputs / name)}")


if __name__ == "__main__":
    main()
