"""Picture tools (Pillow). Originals keep their pixels and metadata."""
import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

from toolkit import ToolError, api, op, param, regular_file, resource, open_picture
from tool_pdf import PICTURES
from tool_overlay import color

TYPES = [["png", "PNG", "PNG"], ["jpg", "JPEG", "JPEG"], ["webp", "WebP", "WebP"], ["tiff", "TIFF", "TIFF"], ["bmp", "BMP", "BMP"]]
KEEP = [["same", "Same as the original", "نفس نوع الأصل"], *TYPES]


def load(source):
    try:
        image = open_picture(source)
        if image.width * image.height > 120_000_000:
            raise ToolError("The picture is too large.", "الصورة كبيرة جدًا.")
        icc = image.info.get("icc_profile")
        image = ImageOps.exif_transpose(image)
        image.load()
        if icc:
            image.info["icc_profile"] = icc
        return image
    except (OSError, SyntaxError, Image.DecompressionBombError) as error:
        if isinstance(error, FileNotFoundError):
            raise
        raise ToolError(f"{Path(source).name} is not a readable picture.", f"الملف {Path(source).name} ليس صورة قابلة للقراءة.") from None


def store(image, target, quality=90):
    ext = Path(target).suffix.lower()
    keep = {"icc_profile": image.info["icc_profile"]} if image.info.get("icc_profile") else {}
    if ext in (".jpg", ".jpeg", ".bmp"):
        if image.mode in ("RGBA", "LA", "P", "PA"):
            clear = image.convert("RGBA")
            image = Image.new("RGB", clear.size, "white")
            image.paste(clear, mask=clear.getchannel("A"))
        elif image.mode not in ("RGB", "L"):
            image = image.convert("RGB")
    if ext in (".jpg", ".jpeg"):
        image.save(target, "JPEG", quality=quality, optimize=True, progressive=True, **keep)
    elif ext == ".webp":
        image.save(target, "WEBP", quality=quality, method=4, **keep)
    elif ext in (".tif", ".tiff"):
        image.save(target, "TIFF", compression="tiff_deflate", **keep)
    elif ext == ".gif":
        image.convert("P", palette=Image.ADAPTIVE).save(target, "GIF")
    else:
        image.save(target, {".png": "PNG", ".bmp": "BMP"}[ext], **(keep if ext == ".png" else {}))


@op("image.convert", "Change picture type", "تغيير نوع الصورة", "PNG, JPEG, WebP, TIFF or BMP", "PNG أو JPEG أو WebP أو TIFF أو BMP",
    PICTURES, "param", [param("format", "choice", "New type", "النوع الجديد", "png", choices=TYPES),
                        param("quality", "int", "Quality for JPEG and WebP", "الجودة في JPEG وWebP", 90, min=10, max=100, advanced=True)], suffix="converted")
def convert(job, source, target, p):
    store(load(source), target, p["quality"])


@op("image.resize", "Resize pictures", "تغيير مقاس الصور", "Set the longest side; the shape stays the same", "حدد أطول ضلع، والنسب تبقى كما هي",
    PICTURES, "same", [param("edge", "int", "Longest side (pixels)", "أطول ضلع (بكسل)", 1600, min=16, max=20000),
                       param("enlarge", "bool", "Enlarge small pictures too", "تكبير الصور الصغيرة أيضًا", False, advanced=True)], suffix="resized")
def resize(job, source, target, p):
    image = load(source)
    scale = p["edge"] / max(image.size)
    if scale < 1 or p["enlarge"]:
        info = image.info
        if image.mode in ("P", "1"):
            image = image.convert("RGBA")
        image = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))), Image.LANCZOS)
        image.info = info
    store(image, target)


@op("image.compress", "Make pictures smaller", "ضغط الصور", "Smaller files for sending", "ملفات أصغر للإرسال",
    PICTURES, "param", [param("format", "choice", "Picture type", "نوع الصورة", "jpg", choices=[TYPES[1], TYPES[2]]),
                        param("quality", "int", "Quality", "الجودة", 70, min=10, max=95)], suffix="smaller")
def compress(job, source, target, p):
    store(load(source), target, p["quality"])
    before, after = source.stat().st_size, Path(target).stat().st_size
    share = round(100 - after * 100 / max(1, before))
    return dict(en=f"{share}% smaller" if share > 0 else "The original was already smaller", ar=f"أصغر بنسبة {share}٪" if share > 0 else "الأصل كان أصغر بالفعل")


@op("image.enhance", "Improve light and colour", "تحسين الإضاءة والألوان", "Brightness, contrast, sharpness or grey", "السطوع والتباين والحدة أو أبيض وأسود",
    PICTURES, "same", [param("auto", "bool", "Automatic light", "ضبط الإضاءة تلقائيًا", True), param("brightness", "int", "Brightness %", "السطوع ٪", 100, min=10, max=300),
                       param("contrast", "int", "Contrast %", "التباين ٪", 100, min=10, max=300), param("sharpness", "int", "Sharpness %", "الحدة ٪", 100, min=0, max=400),
                       param("grey", "bool", "Grey picture", "صورة رمادية", False)], suffix="improved")
def enhance(job, source, target, p):
    image = adjust(load(source), p["brightness"], p["contrast"], 100, p["sharpness"], p["auto"], p["grey"])
    store(image, target)


def adjust(image, brightness=100, contrast=100, saturation=100, sharpness=100, auto=False, grey=False):
    info = image.info
    alpha = image.getchannel("A") if image.mode in ("RGBA", "LA") else None
    image = image.convert("RGB")
    if auto:
        image = ImageOps.autocontrast(image, cutoff=0.5, preserve_tone=True)
    for kind, value in ((ImageEnhance.Brightness, brightness), (ImageEnhance.Contrast, contrast), (ImageEnhance.Color, saturation), (ImageEnhance.Sharpness, sharpness)):
        if value != 100:
            image = kind(image).enhance(value / 100)
    if grey:
        image = image.convert("L").convert("RGB")
    if alpha:
        image.putalpha(alpha)
    image.info = info
    return image


@op("image.watermark", "Put text on pictures", "كتابة نص على الصور", "Your name or a note on every picture", "اسمك أو ملاحظة على كل صورة",
    PICTURES, "same", [param("text", "text", "Text", "النص", "", required=True),
                       param("place", "choice", "Place", "المكان", "corner", choices=[["corner", "Bottom corner", "الركن السفلي"], ["center", "Center", "الوسط"], ["top", "Top", "أعلى"]]),
                       param("size", "int", "Text size (% of width)", "حجم النص (٪ من العرض)", 5, min=1, max=30), param("opacity", "int", "Strength %", "الوضوح ٪", 60, min=5, max=100),
                       param("color", "color", "Colour", "اللون", "#FFFFFF")], suffix="marked")
def watermark(job, source, target, p):
    image = load(source)
    store(draw_text(image, p["text"], p["place"], p["size"], p["opacity"], color(p["color"])), target)


def draw_text(image, text, place, size, opacity, rgb):
    """Shaped text through the PDF text layer, so Arabic joins correctly."""
    import pypdfium2 as pdfium
    import tool_overlay as overlay
    info = image.info
    base = image.convert("RGBA")
    points = max(8, base.width * size / 100)
    width = min(base.width - 8, overlay.text_width(text, points) + 4)
    layer = overlay.text_layer(width, points * 1.5 + 2, text, 0, 0, points, (0, 0, 0), single=True)
    data = io.BytesIO()
    layer.save(data)
    page = pdfium.PdfDocument(data.getvalue())[0]
    ink = ImageOps.invert(page.render(scale=1, grayscale=True).to_pil().convert("L"))
    stamp = Image.new("RGBA", ink.size, (*rgb, 0))
    stamp.putalpha(ink.point(lambda v: v * opacity // 100))
    shadow = Image.new("RGBA", ink.size, ((0, 0, 0) if sum(rgb) > 380 else (255, 255, 255)) + (0,))
    shadow.putalpha(ink.point(lambda v: v * opacity // 200))
    gap = max(4, base.width // 50)
    x = {"corner": base.width - stamp.width - gap}.get(place, (base.width - stamp.width) // 2)
    y = {"corner": base.height - stamp.height - gap, "center": (base.height - stamp.height) // 2, "top": gap}[place]
    base.alpha_composite(shadow, (max(0, x + 1), max(0, y + 1)))
    base.alpha_composite(stamp, (max(0, x), max(0, y)))
    base.info = info
    return base if image.mode in ("RGBA", "LA", "P", "PA") else base.convert("RGB")


# The interactive picture editor ---------------------------------------

@api("image.apply")
def apply(job, path, session, action, args=None, **unused):
    """One edit step: read a private revision, write the next as PNG."""
    import uuid
    args = args or {}
    image = load(regular_file(path, PICTURES))
    if action == "crop":
        x, y, w, h = (int(args[k]) for k in ("x", "y", "w", "h"))
        box = max(0, x), max(0, y), min(image.width, x + w), min(image.height, y + h)
        if box[2] - box[0] < 2 or box[3] - box[1] < 2:
            raise ToolError("Drag over the part you want to keep.", "اسحب على الجزء الذي تريد الاحتفاظ به.")
        image = image.crop(box)
    elif action == "rotate":
        image = image.rotate(-int(args["angle"]), expand=True, resample=Image.BICUBIC, fillcolor="white" if image.mode == "RGB" else None)
    elif action == "flip":
        image = ImageOps.mirror(image) if args.get("way") != "vertical" else ImageOps.flip(image)
    elif action == "resize":
        image = image.convert("RGBA" if "A" in image.mode or image.mode == "P" else "RGB").resize((int(args["w"]), int(args["h"])), Image.LANCZOS)
    elif action == "adjust":
        image = adjust(image, **{k: v for k, v in args.items()})
    elif action == "text":
        image = draw_text(image, args["text"], args.get("place", "corner"), int(args.get("size", 5)), int(args.get("opacity", 90)), color(args.get("color", "#FFFFFF")))
    elif action == "scan":
        from tool_scan import straighten
        image = straighten(image)
    elif action != "open":
        raise ToolError("Unknown edit.", "تعديل غير معروف.")
    target = Path(session) / f"img-{uuid.uuid4().hex}.png"
    if image.mode not in ("RGB", "RGBA", "L"):
        image = image.convert("RGBA" if "transparency" in image.info else "RGB")
    image.save(target, compress_level=1)
    return dict(path=str(target), w=image.width, h=image.height)


@api("image.publish")
def publish(job, path, target, quality=92, **unused):
    from toolkit import Staged
    with Staged(Path(target)) as stage:
        store(load(path), stage, int(quality))
    return {}
