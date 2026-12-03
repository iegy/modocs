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


def page_text(text):
    value = text.get_text_range()
    if len(value) != text.count_chars():
        return value
    # Some PDFs emit each RTL word logically but place words on the line in
    # left-to-right order. Use glyph coordinates only on unambiguous Arabic lines.
    lines = []
    offset = 0
    for line in value.splitlines(keepends=True):
        words = list(re.finditer(r"\S+", line))
        if len(words) > 1 and all(unicodedata.bidirectional(c) in ("AL", "NSM")
                                  for word in words for c in word.group()):
            positions = [text.get_charbox(offset + word.start()) for word in words]
            if max(box[1] for box in positions) - min(box[1] for box in positions) < 8:
                order = sorted(zip(positions, words), key=lambda pair: -pair[0][0])
                ending = line[len(line.rstrip("\r\n")):]
                lines.append(" ".join(word.group() for _, word in order) + ending)
            else:
                lines.append(line)
        else:
            lines.append(line)
        offset += len(line)
    return "".join(lines)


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
