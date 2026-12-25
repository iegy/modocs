"""Editing operations of the Mo PDF editor.

Every edit reads one private revision and writes the next one, so undo is only
a step back in the list and the person's file is never touched before Save.
Coordinates are points from the visible top-left corner of the page.
"""
import datetime
import io
from pathlib import Path
import uuid

from PIL import Image
import pikepdf
from pikepdf import Array, Dictionary, Name, String
import pypdfium2 as pdfium
import pypdfium2.raw as raw

from toolkit import ToolError, api, move_new, page_list, regular_file, unused, open_picture
import tool_overlay as overlay
from tool_pdf import PICTURES, open_pdf, pdfium_open, save

EDITS = {}


def edit(name):
    def register(function):
        EDITS[name] = function
        return function
    return register


@api("pdf.begin")
def begin(job, path, session, password="", **unused_):
    source = regular_file(path, (".pdf",))
    target = Path(session) / f"rev-{uuid.uuid4().hex}.pdf"
    with open_pdf(source, password) as document:
        signed = any(str(f.get("/FT", "")) == "/Sig" and "/V" in f for f in form_fields(document))
        document.save(target)
        return dict(path=str(target), pages=len(document.pages), signed=signed, encrypted=document.is_encrypted)


@api("pdf.apply")
def apply(job, path, session, action, args=None, **unused_):
    """Apply one edit to a revision and return the next revision."""
    target = Path(session) / f"rev-{uuid.uuid4().hex}.pdf"
    if action not in EDITS:
        raise ToolError("Unknown edit.", "تعديل غير معروف.")
    with open_pdf(regular_file(path)) as document:
        result = EDITS[action](document, **(args or {})) or {}
        if "raw" in result:
            target.write_bytes(result.pop("raw"))
        else:
            save(document, target)
    with pdfium_open(target) as check:
        result["pages"] = len(check)
    return dict(path=str(target), **result)


@api("pdf.publish")
def publish(job, path, target, replace="", **unused_):
    """Copy the chosen revision to a new file, or over the file it came from
    while keeping the earlier version beside it."""
    import shutil
    target = Path(target)
    stage = target.parent / (".modocs-" + uuid.uuid4().hex + ".pdf")
    try:
        shutil.copyfile(regular_file(path), stage)
        with open(stage, "r+b") as output:
            import os
            os.fsync(output.fileno())
        if replace and target.exists():
            backup = unused(target.parent, target.stem + ".previous", target.suffix)
            move_new(target, backup)
            try:
                move_new(stage, target)
            except OSError:
                move_new(backup, target)
                raise
            return dict(backup=str(backup))
        move_new(stage, target)
        return {}
    finally:
        stage.unlink(missing_ok=True)


@api("pdf.look")
def look(job, path, session, page=0, scale=1.0, **unused_):
    """One page as a picture, with its size in points for placing edits."""
    with pdfium_open(regular_file(path)) as document:
        sheet = document[page]
        w, h = sheet.get_size()
        scale = max(0.1, min(4.0, scale, (30_000_000 / (w * h)) ** 0.5))
        target = Path(session) / "look.bmp"
        sheet.render(scale=scale).to_pil().convert("RGB").save(target)
        return dict(file=str(target), w=w, h=h, pages=len(document))


@api("pdf.select")
def select(job, path, page, x1, y1, x2, y2, **unused_):
    """The text between two points, as one rectangle per line."""
    with pdfium_open(regular_file(path)) as document:
        sheet = document[page]
        w, h = sheet.get_size()
        box, turn = sheet.get_cropbox(), sheet.get_rotation()
        if turn:
            raise ToolError("Turn the page upright before marking its text.", "اعدل اتجاه الصفحة أولًا قبل تظليل النص.")
        view = sheet.get_textpage()
        ends = [view.get_index(box[0] + x, box[3] - y, 3000, 40) for x, y in ((x1, y1), (x2, y2))]
        if None in ends:
            return dict(rects=[], text="")
        first, last = min(ends), max(ends)
        rects = []
        for index in range(view.count_rects(first, last - first + 1)):
            left, bottom, right, top = view.get_rect(index)
            rects.append([left - box[0], box[3] - top, right - left, top - bottom])
        return dict(rects=rects, text=view.get_text_range(first, last - first + 1))


# Pages -----------------------------------------------------------------

@edit("order")
def order(document, pages):
    kept = [document.pages[i] for i in pages]
    if not kept:
        raise ToolError("At least one page must stay.", "يجب أن تبقى صفحة واحدة على الأقل.")
    result = pikepdf.new()
    result.pages.extend(kept)
    data = io.BytesIO()
    save(result, data)
    return dict(raw=data.getvalue())


@edit("rotate")
def rotate(document, pages, angle=90):
    for index in pages:
        document.pages[index].rotate(int(angle), relative=True)


@edit("insert")
def insert(document, after, other=None):
    if other:
        source = regular_file(other, (".pdf", *PICTURES))
        if source.suffix.lower() == ".pdf":
            with open_pdf(source) as part:
                for offset, page in enumerate(part.pages):
                    document.pages.insert(after + offset, page)
                    document.pages[after + offset] = document.pages[after + offset]
                data = io.BytesIO()
                save(document, data)
                return dict(raw=data.getvalue())
        from tool_pdf import frames, picture_page
        for offset, picture in enumerate(frames(source)):
            layer = picture_page(picture)
            document.pages.insert(after + offset, layer.pages[0])
        data = io.BytesIO()
        save(document, data)
        return dict(raw=data.getvalue())
    box = [float(v) for v in document.pages[max(0, after - 1)].mediabox]
    document.add_blank_page(page_size=(abs(box[2] - box[0]), abs(box[3] - box[1])))
    if after < len(document.pages) - 1:
        document.pages.insert(after, document.pages[-1])
        del document.pages[-1]


# Comments and marks ----------------------------------------------------

def now():
    return String(datetime.datetime.now(datetime.timezone.utc).strftime("D:%Y%m%d%H%M%SZ"))


def annotate(document, page, kind, rect, appearance, **more):
    note = Dictionary(Type=Name.Annot, Subtype=Name("/" + kind), Rect=Array(rect), F=4, M=now(),
                      NM=String(uuid.uuid4().hex), AP=Dictionary(N=appearance), **more)
    if "/Annots" not in page:
        page.Annots = document.make_indirect(Array())
    page.Annots.append(document.make_indirect(note))
    return note


def drawing(document, rect, content, resources=None):
    form = document.make_stream(content.encode())
    form.Type, form.Subtype, form.BBox = Name.XObject, Name.Form, Array(rect)
    form.Resources = resources or Dictionary()
    return form


def shade(value):
    return [round(c / 255, 4) for c in overlay.color(value)]


@edit("mark")
def mark(document, page, rects, style="highlight", color="#FFE066", text=""):
    """Highlight, underline or strike text, given one rectangle per line."""
    sheet = document.pages[page]
    boxes = [overlay.page_rect(sheet, *r) for r in rects]
    if not boxes:
        raise ToolError("Select some text first.", "حدد نصًا أولًا.")
    bounds = [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]
    turned = overlay.visible_box(sheet)[1] in (90, 270)
    rgb = shade(color)
    paint = " ".join(map(str, rgb))
    content, quads = [], []
    for x1, y1, x2, y2 in boxes:
        quads += [x1, y2, x2, y2, x1, y1, x2, y1]
        if style == "highlight":
            content.append(f"/M gs {paint} rg {x1} {y1} {x2 - x1} {y2 - y1} re f")
        else:
            at = 0.08 if style == "underline" else 0.45
            line = (f"{x1 + (x2 - x1) * at} {y1} m {x1 + (x2 - x1) * at} {y2} l" if turned
                    else f"{x1} {y1 + (y2 - y1) * at} m {x2} {y1 + (y2 - y1) * at} l")
            content.append(f"{paint} RG 1.2 w {line} S")
    kind = {"highlight": "Highlight", "underline": "Underline", "strike": "StrikeOut"}[style]
    states = Dictionary(ExtGState=Dictionary(M=Dictionary(Type=Name.ExtGState, BM=Name.Multiply)))
    annotate(document, sheet, kind, bounds, drawing(document, bounds, "\n".join(content), states),
             QuadPoints=Array(quads), C=Array(rgb), Contents=String(text))


@edit("note")
def note(document, page, x, y, text, color="#FFD43B"):
    sheet = document.pages[page]
    rect = overlay.page_rect(sheet, x, y, 20, 20)
    x1, y1, x2, y2 = rect
    paint = " ".join(map(str, shade(color)))
    content = (f"{paint} rg 0.25 0.25 0.25 RG 0.8 w {x1 + 1} {y1 + 1} 18 18 re B "
               f"{x1 + 5} {y1 + 13} m {x1 + 15} {y1 + 13} l {x1 + 5} {y1 + 9} m {x1 + 15} {y1 + 9} l {x1 + 5} {y1 + 5} m {x1 + 11} {y1 + 5} l S")
    annotate(document, sheet, "Text", rect, drawing(document, rect, content), Contents=String(text), Name=Name.Note, C=Array(shade(color)))


@edit("ink")
def ink(document, page, strokes, color="#1E50A2", width=2.0):
    sheet = document.pages[page]
    lines = [[overlay.to_page(sheet, x, y) for x, y in stroke] for stroke in strokes if len(stroke) > 1]
    if not lines:
        return
    points = [point for line in lines for point in line]
    rect = [min(p[0] for p in points) - width, min(p[1] for p in points) - width,
            max(p[0] for p in points) + width, max(p[1] for p in points) + width]
    path = " ".join(" ".join(f"{x:.2f} {y:.2f} {'l' if i else 'm'}" for i, (x, y) in enumerate(line)) + " S" for line in lines)
    content = f"{' '.join(map(str, shade(color)))} RG {width} w 1 J 1 j {path}"
    annotate(document, sheet, "Ink", rect, drawing(document, rect, content), C=Array(shade(color)),
             InkList=Array([Array([v for point in line for v in point]) for line in lines]), BS=Dictionary(W=width))


@edit("shape")
def shape(document, page, x, y, w, h, kind="rectangle", color="#D6336C", width=2.0):
    sheet = document.pages[page]
    rect = overlay.page_rect(sheet, x, y, w, h)
    x1, y1, x2, y2 = rect
    pad = width / 2
    if kind == "rectangle":
        path = f"{x1 + pad} {y1 + pad} {x2 - x1 - width} {y2 - y1 - width} re S"
    else:
        cx, cy, rx, ry = (x1 + x2) / 2, (y1 + y2) / 2, (x2 - x1) / 2 - pad, (y2 - y1) / 2 - pad
        k = 0.5523
        path = (f"{cx + rx} {cy} m {cx + rx} {cy + k * ry} {cx + k * rx} {cy + ry} {cx} {cy + ry} c "
                f"{cx - k * rx} {cy + ry} {cx - rx} {cy + k * ry} {cx - rx} {cy} c {cx - rx} {cy - k * ry} {cx - k * rx} {cy - ry} {cx} {cy - ry} c "
                f"{cx + k * rx} {cy - ry} {cx + rx} {cy - k * ry} {cx + rx} {cy} c S")
    annotate(document, sheet, "Square" if kind == "rectangle" else "Circle", rect,
             drawing(document, rect, f"{' '.join(map(str, shade(color)))} RG {width} w {path}"), C=Array(shade(color)), BS=Dictionary(W=width))


def layer_note(document, sheet, layer, x, y, w, h, kind, **more):
    """An annotation whose look is a shaped-text or picture layer."""
    look = document.copy_foreign(layer.pages[0].as_form_xobject())
    turn = overlay.visible_box(sheet)[1]
    look.Matrix = Array({0: [1, 0, 0, 1, 0, 0], 90: [0, 1, -1, 0, 0, 0], 180: [-1, 0, 0, -1, 0, 0], 270: [0, -1, 1, 0, 0, 0]}[turn])
    return annotate(document, sheet, kind, overlay.page_rect(sheet, x, y, w, h), look, **more)


@edit("text")
def text(document, page, x, y, text, size=14, color="#000000", w=0):
    """Add a text box. It stays a removable annotation until the PDF is flattened."""
    if not text.strip():
        raise ToolError("Write some text first.", "اكتب النص أولًا.")
    sheet = document.pages[page]
    limit = overlay.visible_box(sheet)[2][0]
    lines = text.splitlines() or [text]
    width = max(20, min(limit - 4, w or max(overlay.text_width(line, size) for line in lines) + 2))
    height = size * 1.5 * len(overlay.rows_for(text, size, width)) + 2
    x = max(0, min(x, limit - width))
    layer = overlay.text_layer(width, height, text, 0, 0, size, overlay.color(color))
    layer_note(document, sheet, layer, x, y, width, height, "FreeText", Contents=String(text),
               DA=String(f"{' '.join(map(str, shade(color)))} rg /Helv {size} Tf"), Q=2 if overlay.rtl(text) else 0)


@edit("picture")
def picture(document, page, x, y, w, file, h=0, signature=False):
    """Place a picture, stamp or handwritten signature image."""
    source = regular_file(file, PICTURES)
    with open_picture(source) as image:
        image.load()
        clean = image.convert("RGBA")
    if signature:
        clean = lift_ink(clean)
    height = h or w * clean.height / clean.width
    data = io.BytesIO()
    clean.save(data, "PNG")
    data.seek(0)
    layer = overlay.image_layer(w, height, data, 0, 0, w, height)
    layer_note(document, document.pages[page], layer, x, y, w, height, "Stamp", Contents=String("Handwritten signature picture" if signature else ""))


def lift_ink(image):
    """Make the paper behind a photographed signature transparent."""
    grey = image.convert("L")
    low, high = grey.getextrema()
    if high - low < 40 or image.getchannel("A").getextrema()[0] < 250:
        return image
    cut = low + (high - low) * 0.62
    alpha = grey.point(lambda v: 255 if v < cut * 0.8 else 0 if v > cut else int(255 * (cut - v) / (cut * 0.2)))
    image.putalpha(alpha)
    box = alpha.getbbox()
    return image.crop(box) if box else image


@api("pdf.comments")
def comments(job, path, **unused_):
    found = []
    with open_pdf(regular_file(path)) as document:
        for index, page in enumerate(document.pages):
            for place, item in enumerate(page.get("/Annots", [])):
                kind = str(item.get("/Subtype", ""))[1:]
                if kind in ("Link", "Widget", "Popup") or len(found) >= 2000:
                    continue
                found.append(dict(page=index, index=place, kind=kind, text=str(item.get("/Contents", ""))[:500]))
    return dict(items=found)


@edit("uncomment")
def uncomment(document, page, index):
    notes = document.pages[page].get("/Annots")
    if notes is None or not 0 <= index < len(notes):
        raise ToolError("This comment is no longer there.", "هذا التعليق لم يعد موجودًا.")
    del notes[index]


@edit("flatten")
def flatten(document, forms=True):
    """Make comments, text boxes and form answers part of the page."""
    if forms and "/AcroForm" in document.Root:
        document.generate_appearance_streams()
    document.flatten_annotations("all")
    if forms and "/AcroForm" in document.Root:
        del document.Root.AcroForm


# Existing text ---------------------------------------------------------

def text_objects(page):
    """Text runs grouped into the lines people see."""
    view = page.get_textpage()
    height = page.get_height()
    lines = []
    for item in page.get_objects(filter=[raw.FPDF_PAGEOBJ_TEXT], max_depth=1):
        left, bottom, right, top = item.get_bounds()
        size = raw.FPDFTextObj_GetFontSize
        import ctypes
        value = ctypes.c_float()
        size(item, value)
        matrix = item.get_matrix()
        points = abs(value.value * (matrix.d or matrix.b or 1))
        for line in lines:
            if abs(line["base"] - matrix.f) < 1.5 and abs(line["size"] - points) < 1 and \
                    left - line["right"] < points * 1.2 and line["left"] - right < points * 1.2:
                line["objects"].append(item)
                line["left"], line["right"] = min(line["left"], left), max(line["right"], right)
                line["bottom"], line["top"] = min(line["bottom"], bottom), max(line["top"], top)
                break
        else:
            lines.append(dict(objects=[item], left=left, right=right, bottom=bottom, top=top, base=matrix.f, size=points))
    from pdf_view import page_text
    for line in lines:
        words = view.get_text_bounded(line["left"] - 0.5, line["bottom"] - 0.5, line["right"] + 0.5, line["top"] + 0.5)
        line["text"] = logical(words)
        line["y"] = height - line["top"]
    return [line for line in lines if line["text"].strip()]


def logical(text):
    return " ".join(text.replace("\r", " ").replace("\n", " ").split())


@api("pdf.lines")
def lines(job, path, page, **unused_):
    """The editable text lines of a page."""
    with pdfium_open(regular_file(path)) as document:
        sheet = document[page]
        if sheet.get_rotation():
            raise ToolError("Turn the page upright before editing its text.", "اعدل اتجاه الصفحة أولًا قبل تعديل النص.")
        found = [dict(index=i, text=line["text"], x=line["left"], y=line["y"], w=line["right"] - line["left"],
                      h=line["top"] - line["bottom"], size=round(line["size"], 1)) for i, line in enumerate(text_objects(sheet))]
        return dict(items=found[:3000])


@edit("replace")
def replace(document, page, index, text, before):
    """Rewrite one line. The original font is kept when it has every letter;
    otherwise the line is removed and set again in the bundled font."""
    data = io.BytesIO()
    document.save(data)
    view = pdfium.PdfDocument(data.getvalue())
    try:
        sheet = view[page]
        found = text_objects(sheet)
        if not 0 <= index < len(found) or found[index]["text"] != before:
            raise ToolError("The page changed. Select the line again.", "تغيّرت الصفحة. اختر السطر مرة أخرى.")
        line = found[index]
        items = line["objects"]
        same_font = len(items) == 1 and text and not overlay.rtl(text) and not overlay.rtl(before) and set(text) <= set(before)
        color = "#000000"
        import ctypes
        channels = [ctypes.c_uint() for _ in range(4)]
        if raw.FPDFPageObj_GetFillColor(items[0], *channels):
            color = "#%02x%02x%02x" % tuple(c.value for c in channels[:3])
        if same_font:
            encoded = ctypes.create_unicode_buffer(text) if ctypes.sizeof(ctypes.c_wchar) == 2 else None
            buffer = (text + "\0").encode("utf-16-le")
            array = (ctypes.c_ushort * (len(buffer) // 2)).from_buffer_copy(buffer)
            if not raw.FPDFText_SetText(items[0], array):
                same_font = False
        if not same_font:
            for item in items:
                sheet.remove_obj(item)
        sheet.gen_content()
        output = io.BytesIO()
        view.save(output)
    finally:
        view.close()
    kept = "original"
    if not same_font and text.strip():
        kept = "bundled"
        changed = pikepdf.open(io.BytesIO(output.getvalue()))
        target = changed.pages[page]
        w, h = overlay.visible_box(target)[2]
        size = line["size"]
        need = overlay.text_width(text, size)
        room = w - line["left"] if not overlay.rtl(text) else line["right"]
        if need > room > 10:
            size *= room / need
            need = room
        x = line["right"] - need - 0.5 if overlay.rtl(text) else line["left"]
        left, bottom = float(target.cropbox[0]), float(target.cropbox[1])
        top = h - (line["base"] - bottom) - size * 1.05
        layer = overlay.text_layer(w, h, text, max(0, x - left), top, size, overlay.color(color), need + 2, align="L", single=True)
        overlay.stamp(changed, target, layer)
        output = io.BytesIO()
        save(changed, output)
    return dict(raw=output.getvalue(), font=kept)


# Forms -----------------------------------------------------------------

def form_fields(document):
    """Terminal form fields with inherited values resolved."""
    found = []

    def walk(items, name, kind, flags, depth):
        if depth > 12:
            return
        for item in items:
            part = str(item.get("/T", ""))
            full = f"{name}.{part}" if name and part else name or part
            own_kind, own_flags = item.get("/FT", kind), int(item.get("/Ff", flags))
            children = [k for k in item.get("/Kids", []) if "/T" in k]
            if children:
                walk(item.Kids, full, own_kind, own_flags, depth + 1)
            elif own_kind is not None:
                found.append(Field(item, full, str(own_kind), own_flags))
    form = document.Root.get("/AcroForm")
    if form is not None:
        walk(form.get("/Fields", []), "", None, 0, 0)
    return found


class Field:
    def __init__(self, item, name, kind, flags):
        self.item, self.name, self.kind, self.flags = item, name, kind, flags

    def get(self, key, default=None):
        return self.kind if key == "/FT" else self.item.get(key, default)

    def __contains__(self, key):
        return key in self.item

    @property
    def widgets(self):
        return [k for k in self.item.get("/Kids", [])] or [self.item]


def states(field):
    names = []
    for widget in field.widgets:
        for key in widget.get("/AP", Dictionary()).get("/N", Dictionary()).keys():
            if key != "/Off" and key not in names:
                names.append(key)
    return names


@api("pdf.fields")
def fields(job, path, **unused_):
    items = []
    with open_pdf(regular_file(path)) as document:
        for number, field in enumerate(form_fields(document)):
            value = field.get("/V")
            kind = {"/Tx": "text", "/Ch": "choice", "/Btn": "check", "/Sig": "signature"}.get(field.kind)
            if field.kind == "/Btn":
                if field.flags & 0x10000:
                    continue
                kind = "radio" if field.flags & 0x8000 else "check"
            if kind in (None, "signature"):
                continue
            entry = dict(index=number, name=field.name, label=str(field.item.get("/TU", field.name)), kind=kind,
                         readonly=bool(field.flags & 1), required=bool(field.flags & 2), multiline=bool(field.flags & 0x1000))
            if kind == "choice":
                entry["options"] = [str(o[1]) if isinstance(o, pikepdf.Array) else str(o) for o in field.item.get("/Opt", [])]
            elif kind in ("check", "radio"):
                entry["options"] = [s[1:] for s in states(field)]
            entry["value"] = "" if value is None or str(value) == "/Off" else str(value).lstrip("/") if kind in ("check", "radio") else str(value)
            items.append(entry)
    return dict(items=items[:3000])


@edit("fill")
def fill(document, values):
    """Write answers and draw them, so every reader shows shaped Arabic."""
    known = form_fields(document)
    pages = {}
    for page in document.pages:
        for note in page.get("/Annots", []):
            pages[note.objgen] = page
    for number, value in values.items():
        field = known[int(number)]
        if field.flags & 1:
            raise ToolError(f"“{field.name}” is locked in this form.", f"الخانة «{field.name}» مقفلة في هذه الاستمارة.")
        if field.kind == "/Btn":
            choice = "/" + value if value else "/Off"
            if value and choice not in states(field):
                raise ToolError("Choose one of the form's options.", "اختر من خيارات الاستمارة.")
            field.item.V = Name(choice)
            for widget in field.widgets:
                widget.AS = Name(choice) if choice in widget.get("/AP", Dictionary()).get("/N", Dictionary()) else Name.Off
        else:
            field.item.V = String(value)
            for widget in field.widgets:
                draw_answer(document, widget, value, field.flags)
    document.Root.AcroForm.NeedAppearances = False


def draw_answer(document, widget, value, flags):
    x1, y1, x2, y2 = [float(v) for v in widget.Rect]
    w, h = abs(x2 - x1), abs(y2 - y1)
    if w < 2 or h < 2:
        return
    multiline = bool(flags & 0x1000)
    size = 12 if multiline else max(5, min(h * 0.62, 14))
    if value and not multiline:
        need = overlay.text_width(value, size)
        if need > w - 4:
            size = max(4, size * (w - 4) / need)
    shown = "•" * len(value) if flags & 0x2000 else value
    layer = overlay.text_layer(w, h, shown or " ", 2, 1 if multiline else max(0, (h - size * 1.5) / 2), size, box=w - 4, single=not multiline)
    look = document.copy_foreign(layer.pages[0].as_form_xobject())
    widget.AP = Dictionary(N=look)


# Hidden data -----------------------------------------------------------

@edit("redact")
def redact_edit(document, areas=None, terms=None, whole=False):
    from tool_redact import redact
    data = io.BytesIO()
    document.save(data)
    result, counts = redact(data.getvalue(), {int(k): v for k, v in (areas or {}).items()}, terms or [], whole)
    return dict(raw=result, **counts)
