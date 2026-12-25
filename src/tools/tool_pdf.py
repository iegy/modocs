"""Page, layout and content tools for PDF files (pikepdf/qpdf and PDFium)."""
import io
from pathlib import Path
import zlib

from PIL import Image
import pikepdf
import pypdfium2 as pdfium

from toolkit import ToolError, api, op, page_list, param, regular_file, safe_name, open_picture
import tool_overlay as overlay

PDF = (".pdf",)
PICTURES = (".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp", ".gif")
Image.MAX_IMAGE_PIXELS = 120_000_000
PAGES = param("pages", "pages", "Pages (empty = all)", "الصفحات (اتركها فارغة للكل)", "")


def open_pdf(path, password=""):
    try:
        return pikepdf.open(path, password=password or "")
    except pikepdf.PasswordError:
        raise ToolError(f"{Path(path).name} needs its password. Remove the password first.",
                        f"الملف {Path(path).name} محمي بكلمة سر. أزل كلمة السر أولًا.") from None
    except pikepdf.PdfError:
        raise ToolError(f"{Path(path).name} is damaged. Try “Rescue a damaged file”.",
                        f"الملف {Path(path).name} تالف. جرّب أداة «إنقاذ ملف تالف».") from None


def save(document, target, **more):
    document.remove_unreferenced_resources()
    document.save(target, object_stream_mode=pikepdf.ObjectStreamMode.generate, compress_streams=True, **more)


@op("pdf.merge", "Merge PDFs", "دمج ملفات PDF", "Join several PDFs, in the order of the list", "ضم عدة ملفات في ملف واحد بترتيب القائمة",
    PDF, ".pdf", mode="join", suffix="merged")
def merge(job, sources, target, p):
    if len(sources) < 2:
        raise ToolError("Add two or more PDF files.", "أضف ملفين PDF أو أكثر.")
    result = pikepdf.new()
    with result.open_outline() as outline:
        for index, source in enumerate(sources):
            job.step(index / len(sources), source.name)
            with open_pdf(source) as part:
                first = len(result.pages)
                result.pages.extend(part.pages)
                if len(result.pages) > first:
                    outline.root.append(pikepdf.OutlineItem(source.stem, first))
    save(result, target)


@op("pdf.split", "Split a PDF", "تقسيم ملف PDF", "One file per page, or per group of pages", "ملف لكل صفحة أو لكل مجموعة صفحات",
    PDF, "", [param("every", "int", "Pages in each file", "عدد الصفحات في كل ملف", 1, min=1, max=5000)], mode="folder", suffix="parts")
def split(job, source, folder, p):
    with open_pdf(source) as document:
        count = len(document.pages)
        width = len(str(count))
        for first in range(0, count, p["every"]):
            job.step(first / count)
            last = min(count, first + p["every"])
            part = pikepdf.new()
            part.pages.extend(document.pages[first:last])
            name = f"{first + 1:0{width}}" + (f"-{last:0{width}}" if last - first > 1 else "")
            save(part, folder / f"{safe_name(source.stem)} {name}.pdf")


def rebuild(document, order, target):
    """Keep only these pages. Unused objects never reach the new file."""
    result = pikepdf.new()
    result.pages.extend([document.pages[i] for i in order])
    for key in ("/Lang", "/ViewerPreferences"):
        if key in document.Root:
            result.Root[key] = result.copy_foreign(document.Root[key]) if document.Root[key].is_indirect else document.Root[key]
    save(result, target)


@op("pdf.extract", "Keep or reorder pages", "استخراج صفحات أو إعادة ترتيبها", "Write the pages you want, in the order you want", "اكتب الصفحات التي تريدها بالترتيب الذي تريده",
    PDF, ".pdf", [param("pages", "pages", "Pages, for example 3, 1-2", "الصفحات، مثال: ‎3, 1-2", "", required=True)], suffix="pages")
def extract(job, source, target, p):
    with open_pdf(source) as document:
        rebuild(document, page_list(p["pages"], len(document.pages), False), target)


@op("pdf.delete", "Delete pages", "حذف صفحات", "Remove the pages you name", "حذف الصفحات التي تحددها",
    PDF, ".pdf", [param("pages", "pages", "Pages to delete", "الصفحات المطلوب حذفها", "", required=True)], suffix="shorter")
def delete(job, source, target, p):
    with open_pdf(source) as document:
        gone = set(page_list(p["pages"], len(document.pages), False))
        keep = [i for i in range(len(document.pages)) if i not in gone]
        if not keep:
            raise ToolError("At least one page must stay.", "يجب أن تبقى صفحة واحدة على الأقل.")
        rebuild(document, keep, target)


@op("pdf.rotate", "Rotate pages", "تدوير الصفحات", "Turn all pages or only some", "تدوير كل الصفحات أو بعضها",
    PDF, ".pdf", [param("angle", "choice", "Turn", "الاتجاه", "90", choices=[["90", "Right 90°", "يمين ٩٠°"], ["270", "Left 90°", "يسار ٩٠°"], ["180", "Upside down", "نصف دورة"]]), PAGES], suffix="rotated")
def rotate(job, source, target, p):
    with open_pdf(source) as document:
        for index in set(page_list(p["pages"], len(document.pages))):
            document.pages[index].rotate(int(p["angle"]), relative=True)
        save(document, target)


@op("pdf.images_to_pdf", "Pictures to PDF", "صور إلى PDF", "One page for each picture", "صفحة لكل صورة",
    PICTURES, ".pdf", [param("size", "choice", "Page size", "مقاس الصفحة", "a4", choices=[["a4", "A4", "A4"], ["letter", "Letter", "Letter"], ["picture", "Same as the picture", "حسب الصورة"]]),
                       param("margin", "int", "Margin (points)", "الهامش (نقطة)", 20, min=0, max=200, advanced=True)], mode="join", suffix="pictures")
def images_to_pdf(job, sources, target, p):
    result = pikepdf.new()
    for index, source in enumerate(sources):
        job.step(index / len(sources), source.name)
        for picture in frames(source):
            result.pages.extend(picture_page(picture, p["size"], p["margin"]).pages)
    save(result, target)


def frames(source):
    from PIL import ImageOps, ImageSequence
    with open_picture(source) as image:
        if source.suffix.lower() in (".tif", ".tiff"):
            for frame in ImageSequence.Iterator(image):
                yield frame.convert("RGB")
        else:
            yield ImageOps.exif_transpose(image)


def picture_page(picture, size="a4", margin=20):
    if picture.mode in ("RGBA", "LA", "P", "PA"):
        clear = picture.convert("RGBA")
        picture = Image.new("RGB", clear.size, "white")
        picture.paste(clear, mask=clear.getchannel("A"))
    elif picture.mode not in ("RGB", "L"):
        picture = picture.convert("RGB")
    w, h = picture.size
    if size == "picture":
        scale = 72 / 150
        page, margin = (w * scale, h * scale), 0
    else:
        page = {"a4": (595.28, 841.89), "letter": (612, 792)}[size]
        if w > h:
            page = page[::-1]
    fit = min((page[0] - 2 * margin) / w, (page[1] - 2 * margin) / h)
    data = io.BytesIO()
    picture.save(data, "JPEG", quality=90)
    data.seek(0)
    return overlay.image_layer(*page, data, (page[0] - w * fit) / 2, (page[1] - h * fit) / 2, w * fit, h * fit)


@op("pdf.to_images", "PDF to pictures", "PDF إلى صور", "Save each page as a picture", "حفظ كل صفحة كصورة",
    PDF, "", [param("type", "choice", "Picture type", "نوع الصورة", "png", choices=[["png", "PNG", "PNG"], ["jpg", "JPEG (smaller)", "JPEG (أصغر)"]]),
              param("dpi", "int", "Quality (dots per inch)", "الدقة (نقطة لكل بوصة)", 150, min=36, max=600), PAGES], mode="folder", suffix="pictures")
def to_images(job, source, folder, p):
    with pdfium_open(source) as document:
        pages = page_list(p["pages"], len(document))
        width = len(str(len(document)))
        for done, index in enumerate(pages):
            job.step(done / len(pages))
            image = raster(document, index, p["dpi"])
            name = folder / f"{safe_name(source.stem)} {index + 1:0{width}}.{p['type']}"
            if not name.exists():
                image.save(name, dpi=(p["dpi"], p["dpi"]), **({"quality": 88} if p["type"] == "jpg" else {}))


class pdfium_open:
    def __init__(self, source, password=None):
        self.source, self.password = source, password

    def __enter__(self):
        try:
            self.document = pdfium.PdfDocument(self.source, password=self.password)
        except pdfium.PdfiumError as error:
            if "assword" in str(error):
                raise ToolError("This PDF needs its password. Remove the password first.",
                                "ملف PDF محمي بكلمة سر. أزل كلمة السر أولًا.") from None
            raise ToolError("This PDF is damaged. Try “Rescue a damaged file”.",
                            "ملف PDF تالف. جرّب أداة «إنقاذ ملف تالف».") from None
        return self.document

    def __exit__(self, *unused):
        self.document.close()


def raster(document, index, dpi, limit=60_000_000):
    page = document[index]
    try:
        scale = dpi / 72
        w, h = page.get_size()
        if w * h * scale * scale > limit:
            scale = (limit / (w * h)) ** 0.5
        return page.render(scale=scale).to_pil().convert("RGB")
    finally:
        page.close()


@op("pdf.to_text", "PDF to plain text", "PDF إلى نص", "Save the text of the document", "حفظ نص المستند",
    PDF, ".txt", [PAGES], suffix="text")
def to_text(job, source, target, p):
    from pdf_view import read_text
    with pdfium_open(source) as document, open(target, "w", encoding="utf-8", newline="\r\n") as output:
        pages, letters = page_list(p["pages"], len(document)), 0
        for done, index in enumerate(pages):
            job.step(done / len(pages))
            page = document[index]
            text = read_text(page).replace("\r\n", "\n").strip()
            page.close()
            letters += len(text)
            output.write(text + "\n\n")
        if not letters:
            raise ToolError("This PDF has no text. It looks like a scan: use “Make a scan searchable”.",
                            "لا يوجد نص في هذا الملف. يبدو أنه ممسوح ضوئيًا: استخدم «تحويل المسح إلى ملف قابل للبحث».")


@op("pdf.extract_images", "Take pictures out of a PDF", "استخراج الصور من PDF", "Save every picture inside the file", "حفظ كل الصور الموجودة داخل الملف",
    PDF, "", mode="folder", suffix="pictures inside")
def extract_images(job, source, folder, p):
    seen, number = set(), 0
    with open_pdf(source) as document:
        for index, page in enumerate(document.pages):
            job.step(index / len(document.pages))
            for name, raw in page.images.items():
                if raw.objgen in seen and raw.objgen != (0, 0):
                    continue
                seen.add(raw.objgen)
                try:
                    number += 1
                    pikepdf.PdfImage(raw).extract_to(fileprefix=str(folder / f"page {index + 1} picture {number}"))
                except (pikepdf.PdfError, NotImplementedError, ValueError, OSError):
                    number -= 1
    if not number:
        raise ToolError("There are no pictures to take out of this PDF.", "لا توجد صور قابلة للاستخراج في هذا الملف.")
    return dict(en=f"{number} pictures", ar=f"عدد الصور: {number}")


@op("pdf.compress", "Make a PDF smaller", "تصغير حجم PDF", "Shrinks pictures and packs the file", "يضغط الصور ومحتوى الملف",
    PDF, ".pdf", [param("level", "choice", "Quality", "الجودة", "balanced", choices=[["high", "Best quality", "أعلى جودة"], ["balanced", "Balanced", "متوازن"], ["small", "Smallest file", "أصغر حجم"]])], suffix="smaller")
def compress(job, source, target, p):
    edge, quality = {"high": (2400, 85), "balanced": (1600, 72), "small": (1000, 50)}[p["level"]]
    with open_pdf(source) as document:
        images = [o for o in document.objects if isinstance(o, pikepdf.Stream) and o.get("/Subtype") == "/Image"]
        for index, raw in enumerate(images):
            job.step(index / (len(images) + 1))
            shrink(raw, edge, quality)
        document.remove_unreferenced_resources()
        document.save(target, object_stream_mode=pikepdf.ObjectStreamMode.generate, compress_streams=True,
                      recompress_flate=True)
    before, after = source.stat().st_size, Path(target).stat().st_size
    if after >= before:
        Path(target).write_bytes(source.read_bytes())
        return dict(en="Already as small as this tool can make it", ar="الملف مضغوط بالفعل ولا يمكن تصغيره أكثر")
    saved = round(100 - after * 100 / before)
    return dict(en=f"{saved}% smaller", ar=f"أصغر بنسبة {saved}٪")


def shrink(raw, edge, quality):
    if "/Mask" in raw or raw.get("/ImageMask", False) or int(raw.get("/BitsPerComponent", 8)) != 8 or "/Decode" in raw:
        return
    try:
        image = pikepdf.PdfImage(raw).as_pil_image()
        if image.mode not in ("RGB", "L") or min(image.size) < 32:
            return
        size = len(raw.read_raw_bytes())
        if max(image.size) > edge:
            image.thumbnail((edge, edge), Image.LANCZOS)
        data = io.BytesIO()
        image.save(data, "JPEG", quality=quality, optimize=True)
    except (pikepdf.PdfError, NotImplementedError, ValueError, OSError):
        return
    if data.tell() >= size * 0.95:
        return
    raw.write(data.getvalue(), filter=pikepdf.Name.DCTDecode)
    raw.Width, raw.Height = image.size
    raw.ColorSpace = pikepdf.Name.DeviceRGB if image.mode == "RGB" else pikepdf.Name.DeviceGray


POSITION = [["center", "Center", "الوسط"], ["top", "Top", "أعلى"], ["bottom", "Bottom", "أسفل"]]


@op("pdf.watermark", "Add a watermark", "إضافة علامة مائية", "Text or a picture across every page", "نص أو صورة على كل الصفحات",
    PDF, ".pdf", [param("text", "text", "Text", "النص", ""), param("picture", "file", "Or a picture", "أو صورة", "", filter=list(PICTURES)),
                  param("opacity", "int", "Strength %", "الوضوح ٪", 20, min=3, max=100), param("size", "int", "Text size", "حجم الخط", 60, min=8, max=300, advanced=True),
                  param("color", "color", "Colour", "اللون", "#808080", advanced=True), param("angle", "int", "Tilt", "الميل", 45, min=-180, max=180, advanced=True), PAGES], suffix="watermarked")
def watermark(job, source, target, p):
    if not p["text"].strip() and not p["picture"]:
        raise ToolError("Write the watermark text or choose a picture.", "اكتب نص العلامة المائية أو اختر صورة.")
    picture = regular_file(p["picture"], PICTURES) if p["picture"] else None
    with open_pdf(source) as document:
        pages = page_list(p["pages"], len(document.pages))
        for done, index in enumerate(pages):
            job.step(done / len(pages))
            page = document.pages[index]
            w, h = overlay.visible_box(page)[2]
            if picture:
                with open_picture(picture) as image:
                    fit = min(w * 0.6 / image.width, h * 0.6 / image.height)
                    size = image.width * fit, image.height * fit
                layer = overlay.image_layer(w, h, picture, (w - size[0]) / 2, (h - size[1]) / 2, *size, p["opacity"] / 100)
            else:
                text, size = p["text"].strip(), p["size"]
                span = (w * w + h * h) ** 0.5
                size = min(size, size * span * 0.72 / max(1, overlay.text_width(text, size)))
                layer = overlay.text_layer(w, h, text, (w - span) / 2, h / 2 - size * 0.75, size, overlay.color(p["color"]),
                                           span, p["opacity"] / 100, "C", p["angle"])
            overlay.stamp(document, page, layer)
        save(document, target)


@op("pdf.number", "Number the pages", "ترقيم الصفحات", "Print a number on each page", "كتابة رقم على كل صفحة",
    PDF, ".pdf", [param("format", "text", "Text ({n} number, {total} pages)", "النص ({n} الرقم، {total} العدد)", "{n}"),
                  param("start", "int", "Start from", "البداية من", 1, min=0, max=100000),
                  param("place", "choice", "Place", "المكان", "bottom", choices=[["bottom", "Bottom", "أسفل"], ["top", "Top", "أعلى"]]),
                  param("digits", "choice", "Digits", "الأرقام", "western", choices=[["western", "1 2 3", "1 2 3"], ["arabic", "١ ٢ ٣", "١ ٢ ٣"]]),
                  param("size", "int", "Text size", "حجم الخط", 11, min=6, max=60, advanced=True), PAGES], suffix="numbered")
def number(job, source, target, p):
    with open_pdf(source) as document:
        pages = page_list(p["pages"], len(document.pages))
        for done, index in enumerate(pages):
            job.step(done / len(pages))
            page = document.pages[index]
            w, h = overlay.visible_box(page)[2]
            text = p["format"].replace("{n}", str(p["start"] + done)).replace("{total}", str(len(document.pages)))
            if p["digits"] == "arabic":
                text = text.translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
            y = 18 if p["place"] == "top" else h - 18 - p["size"] * 1.5
            overlay.stamp(document, page, overlay.text_layer(w, h, text, 0, y, p["size"], box=w, align="C"))
        save(document, target)


@op("pdf.insert", "Insert pages from another PDF", "إدراج صفحات من ملف PDF آخر", "Add another file, or a blank page, at any place", "إضافة ملف آخر أو صفحة فارغة في أي مكان",
    PDF, ".pdf", [param("other", "file", "PDF to insert (empty = blank page)", "ملف PDF المراد إدراجه (فارغ = صفحة بيضاء)", "", filter=[".pdf"]),
                  param("after", "int", "After page (0 = start)", "بعد الصفحة رقم (٠ = البداية)", 0, min=0, max=100000)], suffix="with insert")
def insert(job, source, target, p):
    with open_pdf(source) as document:
        if p["after"] > len(document.pages):
            raise ToolError(f"This file has {len(document.pages)} pages.", f"عدد صفحات الملف {len(document.pages)}.")
        if p["other"]:
            with open_pdf(regular_file(p["other"], PDF)) as other:
                for offset, page in enumerate(other.pages):
                    document.pages.insert(p["after"] + offset, page)
                save(document, target)
        else:
            near = document.pages[max(0, p["after"] - 1)]
            box = [float(v) for v in near.mediabox]
            document.add_blank_page(page_size=(abs(box[2] - box[0]), abs(box[3] - box[1])))
            document.pages.insert(p["after"], document.pages[-1])
            del document.pages[-1]
            save(document, target)


@api("pdf.pages")
def pages(job, path, session=None, first=0, count=12, width=130, **unused):
    """Thumbnails for the page organizer, written to the private session."""
    with pdfium_open(regular_file(path)) as document:
        total, files = len(document), []
        for index in range(first, min(total, first + count)):
            page = document[index]
            w, h = page.get_size()
            image = page.render(scale=min(width / w, width * 1.42 / h)).to_pil().convert("RGB")
            page.close()
            name = Path(session) / f"thumb-{Path(path).stem}-{index}.bmp"
            image.save(name)
            files.append(str(name))
        return dict(total=total, files=files)


@api("pdf.outline")
def outline(job, path, **unused):
    with pdfium_open(regular_file(path)) as document:
        items = []
        for item in document.get_toc(max_depth=8):
            dest = item.get_dest()
            items.append(dict(level=item.level, title=item.get_title(), page=-1 if dest is None else dest.get_index()))
            if len(items) >= 5000:
                break
        return dict(items=items)
