"""Compare the virtual printer's page geometry and ink against independent Poppler."""
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image, ImageChops, ImageFilter


def raster(path, out):
    # Both synthetic sources have one page. -singlefile alone would silently
    # accept duplicates, or extra blank pages after the first printed page.
    metadata = subprocess.check_output(["pdfinfo", str(path)], text=True)
    if not any(line.split() == ["Pages:", "1"] for line in metadata.splitlines()):
        raise ValueError(f"Expected one fixture page in {path.name}")
    subprocess.run(["pdftoppm", "-singlefile", "-r", "96",
                    "-png", str(path), str(out)], check=True)
    with Image.open(out.with_suffix(".png")) as image:
        return image.convert("L")


def verify(source, printed, temp, spreadsheet=False):
    reference = raster(source, temp / "source")
    actual = raster(printed, temp / "printed")
    # A virtual printer can select the nearest supported sheet. Compare the
    # physical ink bounds at equal DPI before allowing a translation.
    src_box = reference.point(lambda c: 255 if c < 150 else 0).getbbox()
    dst_box = actual.point(lambda c: 255 if c < 150 else 0).getbbox()
    if not src_box or not dst_box:
        raise ValueError("Missing printed glyphs")
    src = reference.crop(src_box)
    dst = actual.crop(dst_box)
    if any(abs(a-b) > max(3, a * .025) for a, b in zip(src.size, dst.size)):
        raise ValueError(f"Ink dimensions at 96 DPI: expected {src.size}, printed {dst.size}")
    # Match independent English/Arabic regions in both directions. Small driver
    # font-hinting differences are allowed, a missing word or blank page is not.
    dst = dst.resize(src.size)
    midpoint = src.height // 2
    for region in [(0,0,src.width,midpoint), (0,midpoint,src.width,src.height)]:
        for a,b in [(src,dst), (dst,src)]:
            ink = a.crop(region).point(lambda c: 255 if c < 150 else 0)
            near = b.filter(ImageFilter.MinFilter(5)).crop(region).point(lambda c: 255 if c < 200 else 0)
            matched = ImageChops.multiply(ink,near).histogram()[255]
            count = ink.histogram()[255]
            print(printed.parent.name, printed.name, src.size, actual.size, region, matched, count, flush=True)
            # The numeric Calc row contains only three short cell values. It can
            # have fewer than 100 dark pixels even in an identical source render.
            minimum = 1 if spreadsheet else 101
            if count < minimum or matched < .9 * count:
                raise ValueError("Print glyph coverage")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        for package in ["mixed-installed", "mixed-portable"]:
            root = Path(sys.argv[2]) / package
            verify(Path(sys.argv[1]), root / "virtual-print.pdf", Path(folder))
            verify(root / "calc-print-source.pdf", root / "calc-print-output.pdf", Path(folder), spreadsheet=True)
