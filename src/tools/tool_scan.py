"""Mo Scan: clean a photographed or scanned page and recognise its text
locally with Tesseract."""
import io
import os
from pathlib import Path
import subprocess

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps, ImageStat

from toolkit import ToolError, api, op, page_list, param, regular_file, scratch
from tool_pdf import PICTURES, frames, pdfium_open, raster

folder = None  # set by the service to the bundled tesseract directory

LANGUAGE = param("language", "choice", "Language of the text", "لغة النص", "ara+eng", choices=[["ara+eng", "Arabic and English", "عربي وإنجليزي"], ["ara", "Arabic", "عربي"], ["eng", "English", "إنجليزي"]])
CLEAN = param("clean", "bool", "Straighten and clean the page first", "عدل الصفحة وتنظيفها أولًا", True)


def command():
    return str(Path(folder) / ("tesseract.exe" if os.name == "nt" else "tesseract")) if folder else "tesseract"


def recognise(job, image, language, kinds, work, dpi=300):
    source = Path(work) / "page.png"
    image.save(source, compress_level=1, dpi=(dpi, dpi))
    environment = dict(os.environ, OMP_THREAD_LIMIT="2")
    data = str(Path(folder) / "tessdata") if folder else os.environ.get("MODOCS_TESSDATA")
    extra = ["--tessdata-dir", data] if data else []
    process = subprocess.Popen([command(), str(source), str(Path(work) / "out"), *extra, "-l", language, "--dpi", str(dpi),
                                # Its noise filter takes the dots of an Arabic line for dirt and drops the whole line.
                                "-c", "textord_noise_rejrows=0",
                                *[part for kind in kinds for part in ("-c", f"tessedit_create_{kind}=1")]],
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, env=environment,
                               **({"creationflags": 0x08000000} if os.name == "nt" else {}))
    while True:
        try:
            _, errors = process.communicate(timeout=0.2)
            break
        except subprocess.TimeoutExpired:
            if job.stopped:
                process.kill()
                process.communicate()
                job.check()
    if process.returncode:
        raise ToolError("Text recognition could not read this page.", "تعذر التعرف على النص في هذه الصفحة.")


def pages_of(source, pages=""):
    """Pictures at a useful OCR size, with the page size in points."""
    if source.suffix.lower() == ".pdf":
        with pdfium_open(source) as document:
            chosen = page_list(pages, len(document))
            for index in chosen:
                page = document[index]
                size = page.get_size()
                page.close()
                yield raster(document, index, 300, 40_000_000), size, len(chosen)
    else:
        for picture in frames(source):
            yield picture.convert("RGB"), None, 1


@op("scan.searchable", "Make a scan searchable", "تحويل المسح إلى ملف قابل للبحث", "A PDF you can search and copy from, without internet", "ملف PDF يمكنك البحث فيه والنسخ منه، بدون إنترنت",
    (".pdf", *PICTURES), ".pdf", [LANGUAGE, CLEAN, param("pages", "pages", "Pages (empty = all)", "الصفحات (اتركها فارغة للكل)", "", advanced=True)], suffix="searchable")
def searchable(job, source, target, p):
    import pikepdf
    result, letters = pikepdf.new(), 0
    with scratch() as work:
        for number, (image, size, count) in enumerate(pages_of(source, p["pages"])):
            job.step(number / max(1, count), f"{number + 1} / {count}")
            image = upscale(image)
            if p["clean"]:
                image = tidy(image)
            recognise(job, image, p["language"], ["pdf", "txt"], work)
            letters += len((Path(work) / "out.txt").read_text(encoding="utf-8").strip())
            with pikepdf.open(Path(work) / "out.pdf") as part:
                page = part.pages[0]
                if size and not p["clean"]:
                    scale(part, page, size)
                result.pages.append(page)
        for page in result.pages:
            for name, raw in page.images.items():
                try:
                    picture = pikepdf.PdfImage(raw).as_pil_image().convert("RGB")
                except (pikepdf.PdfError, NotImplementedError, ValueError):
                    continue
                data = io.BytesIO()
                picture.save(data, "JPEG", quality=78)
                raw.write(data.getvalue(), filter=pikepdf.Name.DCTDecode)
                raw.ColorSpace, raw.BitsPerComponent = pikepdf.Name.DeviceRGB, 8
        result.save(target, compress_streams=True)
    if not letters:
        return dict(en="No text was recognised on these pages.", ar="لم يُتعرف على أي نص في هذه الصفحات.")


def scale(document, page, size):
    box = [float(v) for v in page.mediabox]
    x, y = size[0] / (box[2] - box[0]), size[1] / (box[3] - box[1])
    page.contents_add(f"q {x:.6f} 0 0 {y:.6f} 0 0 cm".encode(), prepend=True)
    page.contents_add(b"Q")
    page.mediabox = [0, 0, *size]


@op("scan.text", "Read text from a picture or scan", "استخراج النص من صورة أو مسح", "Saves the recognised text to a file", "يحفظ النص المستخرج في ملف",
    (".pdf", *PICTURES), ".txt", [LANGUAGE, CLEAN, param("pages", "pages", "Pages (empty = all)", "الصفحات (اتركها فارغة للكل)", "", advanced=True)], suffix="text")
def text(job, source, target, p):
    parts = []
    with scratch() as work:
        for number, (image, _, count) in enumerate(pages_of(source, p["pages"])):
            job.step(number / max(1, count), f"{number + 1} / {count}")
            image = upscale(image)
            recognise(job, tidy(image) if p["clean"] else image, p["language"], ["txt"], work)
            parts.append((Path(work) / "out.txt").read_text(encoding="utf-8").replace("\f", "").strip())
    if not any(parts):
        raise ToolError("No text was recognised. Try a clearer or larger picture.", "لم يُتعرف على أي نص. جرّب صورة أوضح أو أكبر.")
    Path(target).write_text("\n\n".join(parts) + "\n", encoding="utf-8-sig", newline="\r\n")


@op("scan.clean", "Clean a photographed page", "تنظيف صورة صفحة", "Crops the paper, straightens it and removes shadows", "يقص حدود الورقة ويعدل ميلها ويزيل الظلال",
    PICTURES, "param", [param("format", "choice", "Save as", "حفظ بصيغة", "png", choices=[["png", "PNG", "PNG"], ["jpg", "JPEG", "JPEG"]]),
                        param("grey", "bool", "Black and white look", "مظهر أبيض وأسود", False)], suffix="clean")
def clean(job, source, target, p):
    from tool_image import load, store
    image = tidy(straighten(load(source).convert("RGB")))
    store(image.convert("L") if p["grey"] else image, target)


def upscale(image):
    long = max(image.size)
    if long < 1800:
        factor = min(3, 2400 / long)
        image = image.resize((round(image.width * factor), round(image.height * factor)), Image.LANCZOS)
    return image


def tidy(image):
    """Even out paper shade, then correct a small tilt."""
    grey = image.convert("L")
    small = grey.resize((max(1, grey.width // 8), max(1, grey.height // 8)), Image.BOX)
    paper = small.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(9)).resize(grey.size, Image.BILINEAR)
    if ImageStat.Stat(paper).mean[0] > 90:
        flat = Image.merge("RGB", [divide(c, paper) for c in image.convert("RGB").split()])
    else:
        flat = image.convert("RGB")
    angle = tilt(flat)
    if abs(angle) >= 0.2:
        flat = flat.rotate(angle, resample=Image.BICUBIC, expand=True, fillcolor="white")
    return flat


def divide(channel, paper):
    import array
    a, b = channel.tobytes(), paper.tobytes()
    try:
        import numpy as np
        top = np.frombuffer(a, np.uint8).astype(np.uint16) * 250
        return Image.frombytes("L", channel.size, np.minimum(255, top // np.maximum(np.frombuffer(b, np.uint8), 1)).astype(np.uint8).tobytes())
    except ImportError:
        # channel / paper, kept in 8 bits: brighten by how dark the paper is.
        return ImageChops.add(channel, ImageChops.invert(paper).point(lambda v: v * 9 // 10))


def tilt(image):
    """The angle whose horizontal profile is sharpest, in degrees."""
    small = image.convert("L")
    small.thumbnail((900, 900))
    ink = ImageOps.invert(small).point(lambda v: 255 if v > 90 else 0)
    if ImageStat.Stat(ink).mean[0] < 0.6:
        return 0.0

    def score(angle):
        turned = ink.rotate(angle, resample=Image.BILINEAR, fillcolor=0)
        rows = list(turned.resize((1, turned.height), Image.BOX).tobytes())
        return sum((x - y) ** 2 for x, y in zip(rows, rows[1:]))
    best = max((a / 2 for a in range(-20, 21)), key=score)
    best = max((best + a / 10 for a in range(-5, 6)), key=score)
    return best if score(best) > score(0) * 1.05 else 0.0


def straighten(image):
    """Find the paper's four corners and flatten the perspective."""
    corners = paper_corners(image)
    return flatten(image, corners) if corners else image


def paper_corners(image):
    small = image.convert("L")
    small.thumbnail((500, 500))
    ratio = image.width / small.width
    blurred = small.filter(ImageFilter.GaussianBlur(3))
    cut = threshold(blurred)
    mask = blurred.point(lambda v: 255 if v > cut else 0).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))
    w, h = mask.size
    ImageDraw.floodfill(mask, bright(mask, w, h), 128)
    points = [(i % w, i // w) for i, v in enumerate(mask.tobytes()) if v == 128]
    if not w * h * 0.2 < len(points) < w * h * 0.97:
        return None
    found = [min(points, key=lambda p: p[0] + p[1]), max(points, key=lambda p: p[0] - p[1]),
             max(points, key=lambda p: p[0] + p[1]), min(points, key=lambda p: p[0] - p[1])]
    area = abs(sum(found[i][0] * found[(i + 1) % 4][1] - found[(i + 1) % 4][0] * found[i][1] for i in range(4))) / 2
    if not 0.85 < len(points) / max(1, area) < 1.12:
        return None
    return [(x * ratio, y * ratio) for x, y in found]


def bright(mask, w, h):
    for radius in range(0, min(w, h) // 2, 4):
        for x, y in ((w // 2 + radius, h // 2), (w // 2 - radius, h // 2), (w // 2, h // 2 + radius), (w // 2, h // 2 - radius)):
            if mask.getpixel((x, y)) == 255:
                return x, y
    return w // 2, h // 2


def threshold(image):
    counts = image.histogram()
    total, weight = sum(counts), sum(i * c for i, c in enumerate(counts))
    best, cut, low, below = -1, 128, 0, 0
    for i, c in enumerate(counts):
        low += c
        below += i * c
        if not low or low == total:
            continue
        gap = (below / low - (weight - below) / (total - low)) ** 2 * low * (total - low)
        if gap > best:
            best, cut = gap, i
    return cut


def flatten(image, corners):
    """corners: top-left, top-right, bottom-right, bottom-left."""
    a, b, c, d = corners
    length = lambda p, q: ((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2) ** 0.5
    w, h = round(max(length(a, b), length(d, c))), round(max(length(a, d), length(b, c)))
    if w < 20 or h < 20:
        raise ToolError("Move the corners to the edges of the paper.", "حرّك الأركان إلى حدود الورقة.")
    return image.transform((w, h), Image.PERSPECTIVE, solve([(0, 0), (w, 0), (w, h), (0, h)], [a, b, c, d]), Image.BICUBIC)


def solve(target, source):
    rows = []
    for (x, y), (u, v) in zip(target, source):
        rows.append([x, y, 1, 0, 0, 0, -u * x, -u * y, u])
        rows.append([0, 0, 0, x, y, 1, -v * x, -v * y, v])
    for i in range(8):
        pivot = max(range(i, 8), key=lambda r: abs(rows[r][i]))
        if abs(rows[pivot][i]) < 1e-9:
            raise ToolError("The corners must form a page.", "يجب أن تشكل الأركان صفحة.")
        rows[i], rows[pivot] = rows[pivot], rows[i]
        rows[i] = [v / rows[i][i] for v in rows[i]]
        for r in range(8):
            if r != i:
                rows[r] = [v - rows[r][i] * w for v, w in zip(rows[r], rows[i])]
    return [row[8] for row in rows]


@api("scan.page")
def page(job, path, session, corners=None, mode="colour", turn=0, **unused):
    """One page of the scanning workspace: corners, clean look, rotation."""
    import uuid
    from tool_image import load
    image = load(regular_file(path, PICTURES)).convert("RGB")
    found = corners or paper_corners(image) or [(0, 0), (image.width, 0), (image.width, image.height), (0, image.height)]
    result = flatten(image, [tuple(c) for c in found]) if corners or found[0] != (0, 0) else image
    if turn:
        result = result.rotate(-turn, expand=True)
    if mode != "photo":
        result = tidy(result)
    if mode == "grey":
        result = result.convert("L")
    target = Path(session) / f"scan-{uuid.uuid4().hex}.png"
    result.save(target, compress_level=1)
    return dict(path=str(target), corners=[list(c) for c in found], w=image.width, h=image.height)


@api("scan.ready")
def ready(job, **unused):
    try:
        found = subprocess.run([command(), "--version"], capture_output=True, timeout=20, **({"creationflags": 0x08000000} if os.name == "nt" else {}))
        return dict(ready=found.returncode == 0, version=found.stdout.decode("utf-8", "replace").splitlines()[0] if found.stdout else "")
    except OSError:
        return dict(ready=False, version="")
