"""TMO documents (.tmo) through the owner's TMO engine.

Engine: https://github.com/iegy/tmo (Apache-2.0), pinned in third_party/tmo.
"""
import base64
from html import escape
from pathlib import Path
import re

from toolkit import Staged, ToolError, api, op, param, regular_file, scratch

HEX = re.compile(r"#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?")
SOURCES = (".md", ".docx", ".pdf", ".html", ".htm", ".txt")
PAPER = param("paper", "choice", "Paper", "مقاس الورق", "a4", choices=[["a4", "A4", "A4"], ["a5", "A5", "A5"], ["b5", "B5", "B5"], ["a3", "A3", "A3"], ["letter", "Letter", "Letter"], ["legal", "Legal", "Legal"], ["a4-landscape", "A4 landscape", "A4 بالعرض"]])


def engine():
    try:
        import tmo
        return tmo
    except ImportError:
        raise ToolError("The TMO engine is missing from this copy of MoDocs.", "محرك TMO غير موجود في هذه النسخة من MoDocs.") from None


def load(source, password=None):
    tmo = engine()
    try:
        if tmo.is_encrypted(source) and not password:
            raise ToolError("This TMO file is locked. Write its password.", "ملف TMO مقفول. اكتب كلمة السر.")
        return tmo.open(source, password or None)
    except tmo.TmoError as error:
        if password:
            raise ToolError("The password is not correct, or the file is damaged.", "كلمة السر غير صحيحة أو الملف تالف.") from None
        raise ToolError(f"This TMO file is damaged: {error}", "ملف TMO تالف أو غير سليم.") from None


@op("convert.to_tmo", "Make a TMO document", "إنشاء مستند TMO", "From Markdown, Word, PDF, HTML or text", "من Markdown أو وورد أو PDF أو HTML أو نص",
    SOURCES, ".tmo", [PAPER], suffix="TMO")
def to_tmo(job, source, target, p):
    Path(target).write_bytes(build(source, p["paper"]))


def build(source, paper):
    tmo = engine()
    ext = source.suffix.lower()
    try:
        if ext in (".md", ".txt"):
            from tool_text import decode
            text = decode(source.read_bytes())[0]
            if ext == ".txt":
                text = "\n\n".join("".join("\\" + c if c in "\\`*_{}[]<>()#+-.!|~$" else c for c in line) for line in text.splitlines())
            images = {}
            if ext == ".md":
                for name in re.findall(r"!\[[^\]]*\]\(([^)\s]+)", text):
                    file = source.parent / name
                    if ".." not in Path(name).parts and not Path(name).is_absolute() and "://" not in name and file.is_file() and file.stat().st_size < 50 * 1024**2:
                        images[name] = file.read_bytes()
            return tmo.build(text, paper=paper, title="" if ext == ".md" else source.stem, images=images)
        if ext == ".docx":
            from office_input import check_package
            check_package(source)
        found = tmo.import_file(source, "html" if ext == ".htm" else None)
        images = {i["name"]: base64.b64decode(i["data"]) for i in found["images"]}
        if not found["markdown"].strip():
            raise ToolError("There is no readable text in this file. A scan needs OCR first.", "لا يوجد نص مقروء في الملف. المسح الضوئي يحتاج إلى OCR أولًا.")
        return tmo.build(found["markdown"], paper=paper, title=found["title"] or source.stem, author=found["author"], images=images)
    except tmo.TmoError as error:
        raise ToolError(f"{source.name} could not be read: {error}", f"تعذرت قراءة {source.name}.") from None


@op("convert.tmo_pdf", "TMO to PDF", "TMO إلى PDF", "Same look, with real searchable text", "نفس الشكل مع نص حقيقي قابل للبحث", (".tmo",), ".pdf",
    [param("password", "password", "Password, if the file is locked", "كلمة السر لو الملف مقفول", "", advanced=True)], suffix="PDF", secret=True)
def to_pdf(job, source, target, p):
    Path(target).write_bytes(load(source, p["password"]).to_pdf(source.name))


@op("convert.tmo_word", "TMO to Word", "TMO إلى وورد", "Continue the document in Mo Writer", "أكمل المستند في Mo Writer", (".tmo",), ".docx",
    [param("password", "password", "Password, if the file is locked", "كلمة السر لو الملف مقفول", "", advanced=True)], suffix="Word", secret=True)
def to_word(job, source, target, p):
    from tool_office import FILTERS, convert
    with scratch() as folder:
        page = Path(folder) / "text.html"
        page.write_text(html_of(load(source, p["password"])), encoding="utf-8")
        (Path(folder) / "work").mkdir()
        convert(job, page, target, FILTERS["docx"], Path(folder) / "work", ["--infilter=HTML (StarWriter)"])


@op("protect.tmo_lock", "Lock a TMO document", "قفل مستند TMO بكلمة سر", "AES-256-GCM", "تشفير AES-256-GCM", (".tmo",), ".tmo",
    [param("password", "password", "Password", "كلمة السر", "", required=True), param("repeat", "password", "Repeat the password", "أعد كتابة كلمة السر", "", required=True)], suffix="locked", secret=True)
def lock(job, source, target, p):
    if p["password"] != p["repeat"]:
        raise ToolError("The two passwords are not the same.", "كلمتا السر غير متطابقتين.")
    load(source)
    Path(target).write_bytes(engine().encrypt(source, p["password"]))


@api("tmo.view")
def view(job, path, session, password="", **unused):
    """A private PDF of the document for the native viewer."""
    source = regular_file(path, (".tmo",), 1024**3)
    document = load(source, password)
    target = Path(session) / "view.pdf"
    target.write_bytes(document.to_pdf(source.name))
    info = document.info
    marks = {"valid": ("Signed and unchanged", "موقّع ولم يتغير"), "modified": ("Changed after signing", "تغيّر بعد التوقيع"), "invalid": ("Signature is not valid", "التوقيع غير صالح")}
    return dict(path=str(target), title=info.get("title") or source.stem, pages=document.page_count, encrypted=document.encrypted,
                signatures=[dict(signer=s.get("signer") or "?", fingerprint=s["fingerprint"], state=s["status"]["kind"],
                                 en=marks.get(s["status"]["kind"], marks["invalid"])[0], ar=marks.get(s["status"]["kind"], marks["invalid"])[1]) for s in document.signatures])


# Structured text for other formats ------------------------------------

def html_of(document):
    content = document.content()
    info = document.info
    body = "".join(block(b, document) for b in content["blocks"])
    return page(body, info.get("title") or "", bool(info.get("rtl")), info.get("lang") or "ar")


def page(body, title, right, lang):
    return (f'<!DOCTYPE html><html lang="{escape(lang)}" dir="{"rtl" if right else "ltr"}"><head><meta charset="utf-8"><title>{escape(title)}</title></head>'
            f'<body dir="{"rtl" if right else "ltr"}">{body}</body></html>')


def inline(items):
    out = []
    for item in items or []:
        text = escape(item.get("text", "")).replace("\n", "<br>")
        for mark in item.get("marks") or []:
            if isinstance(mark, str):
                tag = {"bold": "b", "italic": "i", "underline": "u", "strike": "s", "code": "code", "sup": "sup", "sub": "sub"}.get(mark)
                if tag:
                    text = f"<{tag}>{text}</{tag}>"
            elif "link" in mark and str(mark["link"]).lower().startswith(("http://", "https://", "mailto:")):
                text = f'<a href="{escape(mark["link"])}">{text}</a>'
            elif "color" in mark and HEX.fullmatch(str(mark["color"])):
                text = f'<font color="{mark["color"][:7]}">{text}</font>'
            elif "highlight" in mark and HEX.fullmatch(str(mark["highlight"])):
                text = f'<span style="background:{mark["highlight"][:7]}">{text}</span>'
            elif "size" in mark:
                text = f'<span style="font-size:{int(mark["size"]) / 100:.1f}pt">{text}</span>'
            elif "note" in mark:
                text = f"<sup>{text}</sup>"
        out.append(text)
    return "".join(out)


def direction(text):
    from tool_overlay import rtl
    return "rtl" if rtl(text) else "ltr"


def block(item, document):
    kind = item.get("type")
    text = "".join(t.get("text", "") for t in item.get("content") or [])
    way = f' dir="{direction(text)}"' if text else ""
    if kind == "heading":
        level = min(6, max(1, int(item.get("level", 1))))
        return f"<h{level}{way}>{inline(item['content'])}</h{level}>"
    if kind == "paragraph":
        align = (item.get("style") or {}).get("align")
        if align in ("start", "end"):
            align = "right" if (direction(text) == "rtl") == (align == "start") else "left"
        style = f' style="text-align:{align}"' if align else ""
        return f"<p{way}{style}>{inline(item['content'])}</p>"
    if kind == "code":
        return f"<pre>{escape(item.get('text') or text)}</pre>"
    if kind == "quote":
        return "<blockquote>" + "".join(block(b, document) for b in item.get("blocks", [])) + "</blockquote>"
    if kind == "list":
        tag = "ol" if item.get("ordered") else "ul"
        return f"<{tag}>" + "".join("<li>" + "".join(block(b, document) for b in part) + "</li>" for part in item["items"]) + f"</{tag}>"
    if kind == "table":
        rows = ""
        for row in item["rows"]:
            rows += "<tr>"
            for cell in row:
                cell = dict(blocks=cell) if isinstance(cell, list) else cell
                rows += f'<td colspan="{int(cell.get("colspan", 1))}" rowspan="{int(cell.get("rowspan", 1))}">' + "".join(block(b, document) for b in cell["blocks"]) + "</td>"
            rows += "</tr>"
        return f'<table border="1" cellpadding="4">{rows}</table>'
    if kind == "image" and document is not None:
        found = document.image(item["image"])
        if found:
            return f'<p><img alt="{escape(item.get("alt") or "")}" src="data:{found[1] or "image/png"};base64,{base64.b64encode(found[0]).decode()}"></p>'
    if kind == "page_break":
        return '<p style="page-break-before:always"></p>'
    if kind == "math":
        return f'<p dir="ltr" align="center">{escape(item["text"])}</p>'
    if kind == "footnote":
        return "<blockquote>" + "".join(block(b, document) for b in item.get("blocks", [])) + "</blockquote>"
    if kind == "field":
        return f'<p>{escape(item["label"])}: ____________</p>'
    if kind == "drawing":
        return f'<p>[{escape(item["alt"])}]</p>'
    return f"<p{way}>{inline(item['content'])}</p>" if text else ""


def pdf_html(source):
    """Readable paragraphs from a PDF. A PDF made by TMO returns its own structure."""
    from tool_pdf import open_pdf, pdfium_open
    from tool_redact import words_of
    from tool_overlay import rtl
    with open_pdf(source) as document:
        original = next((document.attachments[n].get_file().read_bytes() for n in document.attachments if n.lower().endswith(".tmo")), None)
    if original:
        with scratch() as folder:
            file = Path(folder) / "original.tmo"
            file.write_bytes(original)
            return html_of(load(file))
    lines = []
    with pdfium_open(source) as document:
        for index in range(len(document)):
            sheet = document[index]
            groups = []
            for text, box in sorted(words_of(sheet), key=lambda w: (w[1][1] + w[1][3]) / 2):
                middle = (box[1] + box[3]) / 2
                if groups and abs(groups[-1]["y"] - middle) < (box[3] - box[1]) * 0.45:
                    groups[-1]["words"].append((text, box))
                else:
                    groups.append(dict(y=middle, words=[(text, box)]))
            width = sheet.get_width()
            sheet.close()
            for group in groups:
                right = sum(rtl(t) for t, _ in group["words"]) * 2 > len(group["words"])
                words = order(sorted(group["words"], key=lambda w: w[1][0]), right)
                boxes = [b for _, b in group["words"]]
                lines.append(dict(text=" ".join(words), rtl=right, size=max(b[3] - b[1] for b in boxes), top=min(b[1] for b in boxes), bottom=max(b[3] for b in boxes),
                                  left=min(b[0] for b in boxes), right=max(b[2] for b in boxes), page=index, width=width))
    if not lines:
        raise ToolError("There is no readable text in this PDF. A scan needs OCR first.", "لا يوجد نص مقروء في الملف. المسح الضوئي يحتاج إلى OCR أولًا.")
    sizes = sorted(line["size"] for line in lines for _ in range(max(1, len(line["text"]) // 10)))
    normal = sizes[len(sizes) // 2]
    edge = max(line["right"] for line in lines) if any(line["rtl"] for line in lines) else 0
    body, para = [], []

    def flush():
        if para:
            text = escape(" ".join(line["text"] for line in para))
            big = para[0]["size"] / normal
            tag = "h1" if big > 1.6 else "h2" if big > 1.25 else "p"
            body.append(f'<{tag} dir="{"rtl" if para[0]["rtl"] else "ltr"}">{text}</{tag}>')
            para.clear()
    for line in lines:
        if para:
            last = para[-1]
            full = last["left"] < last["width"] * 0.22 if last["rtl"] else last["right"] > last["width"] * 0.72
            near = line["page"] != last["page"] or line["top"] - last["bottom"] < last["size"] * 0.9
            if not (near and full and line["rtl"] == last["rtl"] and abs(line["size"] - last["size"]) < normal * 0.15):
                flush()
        para.append(line)
    flush()
    right = sum(line["rtl"] for line in lines) * 2 > len(lines)
    return page("".join(body), Path(source).stem, right, "ar" if right else "en")


def order(words, right):
    """Words in reading order: opposite-direction runs keep their own order."""
    from tool_overlay import rtl
    if not right:
        runs, out = [], []
        for text, _ in words:
            if runs and runs[-1][0] == rtl(text):
                runs[-1][1].append(text)
            else:
                runs.append([rtl(text), [text]])
        for way, items in runs:
            out += items[::-1] if way else items
        return out
    runs, out = [], []
    for text, _ in reversed(words):
        latin = any(c.isascii() and c.isalpha() for c in text)
        if runs and runs[-1][0] == latin:
            runs[-1][1].append(text)
        else:
            runs.append([latin, [text]])
    for latin, items in runs:
        out += items[::-1] if latin else items
    return out
