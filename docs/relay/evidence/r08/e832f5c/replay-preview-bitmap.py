"""Replay the pinned PDFium preview calls on the previously failing two-page PDF."""
from ctypes import c_ubyte
from pathlib import Path
from time import perf_counter

from PIL import Image, ImageChops
from pypdfium2 import PDFIUM_INFO, PdfDocument
import pypdfium2_raw as native

fixture = (Path(__file__).parent / "desktop/writer-portable/writer-print/writer-two-preview-pages.pdf")
assert str(PDFIUM_INFO) == "153.0.7999.0"
images = []
with PdfDocument(fixture) as document:
    assert len(document) == 2
    for index in range(len(document)):
        page = document[index]
        try:
            width, height = page.get_size()
            scale = min(2, 1536 / max(width, height))
            x, y = round(width * scale), round(height * scale)
            stride = x * 4
            pixels = (c_ubyte * (stride * y))()
            target = native.FPDFBitmap_CreateEx(x, y, native.FPDFBitmap_BGRx, pixels, stride)
            assert target and max(x, y) <= 1536
            try:
                assert native.FPDFBitmap_FillRect(target, 0, 0, x, y, 0xffffffff)
                start = perf_counter()
                native.FPDF_RenderPageBitmap(target, page, 0, 0, x, y, 0,
                                             native.FPDF_PRINTING | native.FPDF_ANNOT)
                elapsed = (perf_counter() - start) * 1000
                image = Image.frombytes("RGB", (x, y), bytes(pixels), "raw", "BGRX")
                assert image.getpixel((x // 2, y // 2)) == (255, 255, 255)
                assert any(value < 100 for value in image.convert("L").getextrema())
                images.append(image.convert("L"))
                print(f"PASS PDFium page {index + 1}, {x}x{y}, {stride * y} bytes, {elapsed:.1f} ms")
            finally:
                native.FPDFBitmap_Destroy(target)
        finally:
            page.close()
assert ImageChops.difference(*images).getbbox() is not None
print("PASS pinned Linux PDFium renders different content for the two real Windows snapshot pages")
