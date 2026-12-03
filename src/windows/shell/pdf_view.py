"""Private per-document PDFium worker. No form filling or action dispatch."""
import ctypes
import json
import math
import re
import unicodedata
from pathlib import Path
import struct
import sys

import pypdfium2 as pdfium
import pypdfium2.raw as raw

from session_files import snapshot
from worker import contain_process_tree


def logical_text(text):
    value = text.get_text_range()
    count = text.count_chars()
    if count > 60000:
        raise ValueError("Page text exceeds budget")
    if len(value) != count:
        # PDFium may expose a different native character count for ligatures
        # or surrogate pairs. Keep each extracted scalar tied to its source.
        chunks = [text.get_text_range(i, 1) for i in range(count)]
        value = "".join(chunks)
        native = [i for i, chunk in enumerate(chunks) for _ in chunk]
    else:
        native = list(range(count))
    order = []
    offset = 0
    for line in value.splitlines(keepends=True):
        words = list(re.finditer(r"\S+", line))
        if len(words) > 1 and all(unicodedata.bidirectional(c) in ("AL", "NSM")
                                  for word in words for c in word.group()):
            positions = [text.get_charbox(native[offset + word.start()]) for word in words]
            if max(box[1] for box in positions) - min(box[1] for box in positions) < 8:
                # Reorder the word runs; keep every original whitespace scalar.
                last = 0
                indices = []
                for slot, (_, word) in zip(words, sorted(zip(positions, words), key=lambda pair: -pair[0][0])):
                    indices.extend(range(last, slot.start()))
                    indices.extend(range(word.start(), word.end()))
                    last = slot.end()
                indices.extend(range(last, len(line)))
                order.extend(offset + i for i in indices)
                offset += len(line)
                continue
        order.extend(range(offset, offset + len(line)))
        offset += len(line)
    return "".join(value[i] for i in order), [native[i] for i in order]


def page_text(text):
    return logical_text(text)[0]


def glyph_layout(document, index, width, height, target):
    if not 0 <= index < len(document) or min(width, height) < 1 or width * height > 12000000:
        raise ValueError("Invalid glyph viewport")
    page = document[index]
    try:
        text = page.get_textpage()
        try:
            value, indices = logical_text(text)
            offset = 0
            with target.open("wb") as output:
                for char, native in zip(value, indices):
                    length = 2 if ord(char) > 0xffff else 1
                    if not char.isspace():
                        left, bottom, right, top = text.get_charbox(native)
                        x1, y1, x2, y2 = (ctypes.c_int() for _ in range(4))
                        if (raw.FPDF_PageToDevice(page, 0, 0, width, height, 0, left, top, x1, y1)
                            and raw.FPDF_PageToDevice(page, 0, 0, width, height, 0, right, bottom, x2, y2)):
                            output.write(struct.pack("<6i", offset, length, min(x1.value, x2.value), min(y1.value, y2.value),
                                                     max(x1.value, x2.value), max(y1.value, y2.value)))
                    offset += length
        finally:
            text.close()
    finally:
        page.close()


def read_text(page):
    text = page.get_textpage()
    try:
        if text.count_chars() > 60000:
            raise ValueError("Page text exceeds budget")
        return page_text(text)
    finally:
        text.close()


def find_page(document, start, count, query):
    if not 0 <= start < len(document) or not 1 <= count <= 8 or not 1 <= len(query) <= 256:
        raise ValueError("Invalid search")
    for offset in range(count):
        index = (start + offset) % len(document)
        page = document[index]
        try:
            if query.casefold() in read_text(page).casefold():
                return index
        finally:
            page.close()
    return -1


def render(document, index, zoom, target):
    if zoom not in (50, 75, 100, 125, 150, 200) or not 0 <= index < len(document):
        raise ValueError("Invalid view")
    page = document[index]
    try:
        scale = zoom / 75
        w, h = (math.ceil(size * scale) for size in page.get_size())
        if min(w, h) < 1 or max(w, h) > 16384 or w * h > 12000000:
            raise ValueError("Page exceeds rendering budget")
        image = page.render(scale=scale, force_bitmap_format=raw.FPDFBitmap_BGRA, may_draw_forms=False)
        try:
            width, height = image.width, image.height
            size = width * height * 4
            with target.open("wb") as stream:
                stream.write(struct.pack("<2sIHHI", b"BM", 54 + size, 0, 0, 54))
                stream.write(struct.pack("<IiiHHIIiiII", 40, width, -height, 1, 32, 0, size, 0, 0, 0, 0))
                for row in range(height):
                    stream.write(ctypes.string_at(ctypes.addressof(image.buffer) + row * image.stride, width * 4))
        finally:
            image.close()
        return dict(pages=len(document), text=read_text(page))
    finally:
        page.close()


def main():
    contain_process_tree()
    session = Path(sys.argv[2])
    doc = None
    try:
        for line in sys.stdin.buffer:
            try:
                req = json.loads(line)
                if doc is None:
                    doc = pdfium.PdfDocument(snapshot(req["path"], session))
                if req.get("cmd") == "find":
                    result = {"match": find_page(doc, req["page"], req["count"], req["query"])}
                elif req.get("cmd") == "glyphs":
                    glyph_layout(doc, req["page"], req["width"], req["height"], session / "glyphs.bin")
                    result = {}
                else:
                    result = render(doc, req["page"], req["zoom"], session / "page.bmp")
                print(json.dumps(dict(ok=True, **result)), flush=True)
            except Exception as exc:
                print(json.dumps(dict(ok=False, error=type(exc).__name__)), flush=True)
    finally:
        if doc:
            doc.close()


if __name__ == "__main__":
    main()
