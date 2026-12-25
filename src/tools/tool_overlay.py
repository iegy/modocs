"""Shaped Arabic and Latin text, pictures and marks as small PDF layers."""
import io

from fpdf import FPDF
import pikepdf

from toolkit import ToolError, resource

# Amiri keeps letters and their dots in one glyph, so search and copy get words.
FONT = "MoAmiri"


def color(value):
    value = (value or "#000000").lstrip("#")
    if len(value) != 6:
        raise ToolError("Write a colour like #1E50A2.", "اكتب اللون بهذا الشكل: ‎#1E50A2")
    try:
        return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        raise ToolError("Write a colour like #1E50A2.", "اكتب اللون بهذا الشكل: ‎#1E50A2") from None


def sheet(width, height):
    pdf = FPDF(unit="pt", format=(width, height))
    pdf.set_auto_page_break(False)
    pdf.set_margin(0)
    pdf.c_margin = 0
    pdf.add_page()
    pdf.add_font(FONT, "", str(resource("fonts", "Amiri-Regular.ttf")))
    pdf.set_text_shaping(True)
    return pdf


def finish(pdf):
    return pikepdf.open(io.BytesIO(bytes(pdf.output())))


def rtl(text):
    import unicodedata
    for char in text:
        kind = unicodedata.bidirectional(char)
        if kind in ("R", "AL"):
            return True
        if kind == "L":
            return False
    return False


def checked(pdf, text):
    """Refuse text the bundled font cannot draw instead of printing boxes."""
    known = pdf.fonts[FONT.lower()].cmap
    missing = sorted({c for c in text if ord(c) not in known and not c.isspace() and ord(c) not in range(0x200c, 0x2070)})
    if missing:
        raise ToolError("The bundled font has no shape for: " + " ".join(missing[:8]),
                        "الخط المرفق لا يدعم: " + " ".join(missing[:8]))
    return text


def wrapped(pdf, text, width):
    """Break at spaces using shaped widths, so Arabic lines fill the box."""
    rows = []
    for line in text.splitlines() or [""]:
        row = ""
        for word in line.split(" "):
            longer = f"{row} {word}" if row else word
            if row and pdf.get_string_width(longer) > width:
                rows.append(row)
                row = word
            else:
                row = longer
        rows.append(row)
    return rows


def rows_for(text, size, width):
    pdf = sheet(100, 100)
    pdf.set_font(FONT, size=size)
    return wrapped(pdf, checked(pdf, text), width)


def text_layer(width, height, text, x, y, size=14, rgb=(0, 0, 0), box=None, opacity=1.0, align=None, angle=0, single=False):
    """Draw text with its top at y (from the page top)."""
    pdf = sheet(width, height)
    pdf.set_font(FONT, size=size)
    checked(pdf, text)
    pdf.set_text_color(*rgb)
    align = align or ("R" if rtl(text) else "L")
    box = box or width - x

    def draw():
        for number, row in enumerate([text] if single or angle else wrapped(pdf, text, box + 0.5)):
            pdf.x, pdf.y = x, y + number * size * 1.5  # set_x reads a negative x from the right edge.
            pdf.cell(box, size * 1.5, row, align=align)
    with pdf.local_context(fill_opacity=opacity, stroke_opacity=opacity):
        if angle:
            with pdf.rotation(angle, width / 2, height / 2):
                draw()
        else:
            draw()
    return finish(pdf)


def text_width(text, size):
    pdf = sheet(100, 100)
    pdf.set_font(FONT, size=size)
    return pdf.get_string_width(checked(pdf, text))


def image_layer(width, height, picture, x, y, w, h, opacity=1.0):
    pdf = sheet(width, height)
    with pdf.local_context(fill_opacity=opacity, stroke_opacity=opacity):
        pdf.image(str(picture) if not hasattr(picture, "read") else picture, x, y, w, h)
    return finish(pdf)


def visible_box(page):
    """The page box and its rotation, as people see it."""
    box = [float(v) for v in page.cropbox]
    turn = int(page.get("/Rotate", 0)) % 360
    width, height = abs(box[2] - box[0]), abs(box[3] - box[1])
    return box, turn, (height, width) if turn in (90, 270) else (width, height)


def matrix(page):
    """Maps points measured from the visible top-left corner to page space."""
    box, turn, (w, h) = visible_box(page)
    left, bottom = min(box[0], box[2]), min(box[1], box[3])
    base = {0: (1, 0, 0, 1, 0, 0), 90: (0, 1, -1, 0, h, 0), 180: (-1, 0, 0, -1, w, h), 270: (0, -1, 1, 0, 0, w)}[turn]
    a, b, c, d, e, f = base
    return (a, b, c, d, e + left, f + bottom), h


def to_page(page, x, y):
    (a, b, c, d, e, f), height = matrix(page)
    y = height - y
    return a * x + c * y + e, b * x + d * y + f


def page_rect(page, x, y, w, h):
    first, second = to_page(page, x, y), to_page(page, x + w, y + h)
    return [min(first[0], second[0]), min(first[1], second[1]), max(first[0], second[0]), max(first[1], second[1])]


def stamp(document, page, layer, under=False):
    """Merge a layer drawn in the visible orientation into a page."""
    form = document.copy_foreign(layer.pages[0].as_form_xobject())
    name = page.add_resource(form, pikepdf.Name.XObject)
    values = " ".join(f"{v:.6g}" for v in matrix(page)[0])
    content = f"q {values} cm {name} Do Q".encode()
    page.contents_add(b"q", prepend=True)
    page.contents_add(b"Q")
    page.contents_add(content, prepend=under)
