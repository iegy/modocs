"""Offline PDFium prototype. Requires PyMuPDF (fixture only), pypdfium2, Pillow and Poppler."""
import argparse
import json
from importlib.metadata import version
from pathlib import Path
import subprocess

import fitz
import pypdfium2 as pdfium
from PIL import Image, ImageChops, ImageStat


def compare(directory):
    directory.mkdir(parents=True, exist_ok=False)
    source = directory / "synthetic.pdf"
    with fitz.open() as fixture:
        page = fixture.new_page(width=420, height=180)
        page.insert_htmlbox(page.rect, '<h2>MoDocs PDF</h2><p dir="rtl" lang="ar">مرحبا بالعالم</p>')
        fixture.subset_fonts()
        fixture.save(source)
    fonts = subprocess.check_output(["pdffonts", source], text=True)
    rows = fonts.splitlines()[2:]
    if not rows or any(row.split()[-5] != "yes" for row in rows):
        raise ValueError("Fixture lacks embedded fonts")
    with pdfium.PdfDocument(source) as document:
        page = document[0]
        text = page.get_textpage().get_text_bounded()
        if "MoDocs PDF" not in text or not any("\u0600" <= c <= "\u06ff" for c in text):
            raise ValueError("Missing bilingual text")
        rendered = page.render(scale=2).to_pil().convert("RGB")
    rendered.save(directory / "pdfium.png")
    subprocess.run(["pdftoppm", "-scale-to", "840", "-png", "-singlefile", source, directory / "poppler"], check=True)
    with Image.open(directory / "poppler.png") as reference:
        if rendered.size != reference.size:
            raise ValueError("Page dimensions differ")
        # Compare each text region separately so blank margins cannot hide missing glyphs.
        gray = reference.convert("L")
        scores = []
        for band in [(0, 0, 840, 80), (0, 80, 840, 360)]:
            region = gray.crop(band)
            ink = region.point(lambda value: 255 if value < 180 else 0).getbbox()
            if ink is None:
                raise ValueError("Empty reference region")
            diff = ImageChops.difference(rendered.convert("L").crop(band).crop(ink), region.crop(ink))
            scores.append(round(ImageStat.Stat(diff).mean[0], 2))
        print(json.dumps(dict(pypdfium2=version("pypdfium2"), size=rendered.size,
                              embedded_fonts=len(rows), text_region_mean_abs_difference=scores)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("new_output_directory", type=Path)
    compare(parser.parse_args().new_output_directory)
