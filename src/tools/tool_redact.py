"""Permanent redaction.

A redacted page is drawn to pixels, the marked areas are painted over, and the
page is replaced by that picture. Nothing of the old page objects is copied.
Words outside the marks return as an invisible searchable layer. The result is
checked by reading it back; a surviving marked word fails the operation.
"""
import io
import re

from PIL import ImageDraw
import pikepdf
import pypdfium2 as pdfium

from toolkit import Job, ToolError, op, param
import tool_overlay as overlay

DPI = 200


def folded(text):
    """Compare without Arabic vowel marks, tatweel or case."""
    text = re.sub(r"[\u064b-\u065f\u0670\u0640\u200b-\u200f]", "", text)
    return text.translate(str.maketrans("أإآٱىة", "ااااي\u0647")).casefold()


def words_of(page):
    """Visible words with boxes measured from the visible top-left."""
    view = page.get_textpage()
    count = view.count_chars()
    words, letters, box = [], "", None
    w, h = page.get_size()
    left0, bottom0, right0, top0 = page.get_cropbox()
    turn = page.get_rotation()

    def seen(l, b, r, t):
        l, r, b, t = l - left0, r - left0, b - bottom0, t - bottom0
        if turn == 90:
            return [b, l, t, r]
        if turn == 180:
            return [w - r, b, w - l, t]
        if turn == 270:
            return [w - t, h - r, w - b, h - l]
        return [l, h - t, r, h - b]
    for index in range(count + 1):
        char = view.get_text_range(index, 1) if index < count else " "
        if not char.strip():
            if letters:
                words.append((letters, box))
            letters, box = "", None
            continue
        area = seen(*view.get_charbox(index, loose=True))
        letters += char
        box = area if box is None else [min(box[0], area[0]), min(box[1], area[1]), max(box[2], area[2]), max(box[3], area[3])]
    view.close()
    return words


def matches(words, term):
    """Word runs containing the term, including terms that span words."""
    parts = folded(term).split()
    if not parts:
        return []
    plain = [folded(text) for text, _ in words]
    found = []
    for i in range(len(plain) - len(parts) + 1):
        if len(parts) == 1:
            if parts[0] in plain[i]:
                found.append(i)
        else:
            for order in (parts, parts[::-1]):  # Arabic runs may be stored visually.
                if plain[i].endswith(order[0]) and plain[i + len(parts) - 1].startswith(order[-1]) and plain[i + 1:i + len(parts) - 1] == order[1:-1]:
                    found.extend(range(i, i + len(parts)))
    return sorted(set(found))


def redact(data, areas, terms, whole=False, job=None, keep_text=True):
    """areas: {page: [[x, y, w, h], ...]}. Returns the new file and counts."""
    job = job or Job()
    terms = [t.strip() for t in terms if t.strip()]
    source = pdfium.PdfDocument(data)
    original = pikepdf.open(io.BytesIO(data))
    result = pikepdf.new()
    hits, touched = 0, 0
    try:
        for index in range(len(source)):
            job.step(index / len(source))
            page = source[index]
            marks = [[x, y, x + w, y + h] for x, y, w, h in areas.get(index, [])]
            words = words_of(page) if (terms or marks) else []
            removed = set()
            for term in terms:
                for i in matches(words, term):
                    removed.add(i)
            for i in removed:
                b = words[i][1]
                marks.append([b[0] - 1.5, b[1] - 1.5, b[2] + 1.5, b[3] + 1.5])
            hits += len(removed)
            if not marks and not whole:
                result.pages.append(original.pages[index])
                clean_page(result.pages[-1])
                page.close()
                continue
            touched += 1
            w, h = page.get_size()
            scale = min(DPI / 72, (40_000_000 / (w * h)) ** 0.5)
            image = page.render(scale=scale).to_pil().convert("RGB")
            page.close()
            pen = ImageDraw.Draw(image)
            for x1, y1, x2, y2 in marks:
                pen.rectangle([x1 * scale, y1 * scale, x2 * scale, y2 * scale], fill="black")
            picture = io.BytesIO()
            image.save(picture, "JPEG", quality=88)
            picture.seek(0)
            sheet = overlay.image_layer(w, h, picture, 0, 0, w, h)
            if keep_text:
                keep = [(t, b) for i, (t, b) in enumerate(words) if i not in removed and not any(crosses(b, m) for m in marks)]
                add_hidden(sheet, keep, w, h)
            result.pages.append(sheet.pages[0])
    finally:
        source.close()
        original.close()
    output = io.BytesIO()
    result.remove_unreferenced_resources()
    result.save(output, compress_streams=True, object_stream_mode=pikepdf.ObjectStreamMode.generate)
    verify(output.getvalue(), terms)
    return output.getvalue(), dict(words=hits, redacted_pages=touched)


def crosses(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def add_hidden(sheet, words, w, h):
    pdf = overlay.sheet(w, h)
    pdf.text_mode = 3
    known = pdf.fonts[overlay.FONT.lower()].cmap
    drawn = False
    for text, box in words:
        if any(ord(c) not in known for c in text):
            continue
        # Letters taller than the ones on the page make the gaps between words look too small to be spaces.
        pdf.set_font(overlay.FONT, size=max(2, (box[3] - box[1]) / 1.76))
        pdf.set_stretching(100)  # The measured width includes the stretch of the word before.
        width = pdf.get_string_width(text)
        if width <= 0:
            continue
        pdf.set_stretching(max(20, min(300, 100 * (box[2] - box[0]) / width)))
        pdf.x, pdf.y = box[0], box[1]
        pdf.cell(box[2] - box[0], box[3] - box[1], text)
        drawn = True
    if drawn:
        overlay.stamp(sheet, sheet.pages[0], overlay.finish(pdf))


def clean_page(page):
    """Untouched pages keep their look but lose actions, comments and thumbnails."""
    for key in ("/AA", "/Thumb", "/PieceInfo", "/Metadata", "/B"):
        if key in page:
            del page[key]
    if "/Annots" in page:
        keep = [a for a in page.Annots if str(a.get("/Subtype", "")) == "/Link" and "/A" in a and str(a.A.get("/S", "")) == "/URI"]
        page.Annots = pikepdf.Array(keep)


def verify(data, terms):
    """Read the finished file with two independent parsers."""
    wanted = [folded(t).replace(" ", "") for t in terms]
    if not wanted:
        return
    document = pdfium.PdfDocument(data)
    try:
        for index in range(len(document)):
            page = document[index]
            words = [folded(t) for t, _ in words_of(page)]
            page.close()
            both = "".join(words), "".join(reversed(words))
            if any(term in text for term in wanted for text in both):
                raise ToolError("A marked word could not be removed completely, so no file was written.",
                                "تعذر حذف كلمة محددة بالكامل، لذلك لم يُحفظ أي ملف.")
    finally:
        document.close()


@op("protect.redact", "Black out words for good", "طمس كلمات نهائيًا", "Finds the words and removes them, not just covers them", "يبحث عن الكلمات ويحذفها فعلًا وليس مجرد تغطيتها",
    (".pdf",), ".pdf", [param("terms", "lines", "Words or phrases, one on each line", "الكلمات أو العبارات، كل واحدة في سطر", "", required=True)], suffix="redacted")
def redact_words(job, source, target, p):
    terms = [t for t in p["terms"].splitlines() if t.strip()]
    from tool_pdf import open_pdf
    with open_pdf(source):
        pass
    result, counts = redact(source.read_bytes(), {}, terms, job=job)
    if not counts["words"]:
        raise ToolError("None of these words are in the readable text. A scanned page needs OCR first.",
                        "لم يُعثر على هذه الكلمات في النص المقروء. الصفحات الممسوحة ضوئيًا تحتاج إلى OCR أولًا.")
    target.write_bytes(result)
    return dict(en=f"{counts['words']} words removed on {counts['redacted_pages']} pages. Those pages are now pictures with searchable text.",
                ar=f"حُذفت {counts['words']} كلمة في {counts['redacted_pages']} صفحة. هذه الصفحات أصبحت صورًا مع نص قابل للبحث.")
