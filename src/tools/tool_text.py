"""Plain text with honest encodings, safe previews and an EPUB reader."""
from html import escape
from html.parser import HTMLParser
import json
import os
from pathlib import Path, PurePosixPath
import re
from urllib.parse import unquote, urlsplit
import uuid

from toolkit import ToolError, api, bounded_zip, move_new, op, param, regular_file, unused, open_picture

TEXT = (".txt", ".md", ".markdown", ".html", ".htm", ".json", ".xml", ".csv", ".tsv", ".log", ".ini", ".yaml", ".yml", ".css", ".js", ".py", ".svg", ".srt", ".toml", ".sql", ".tex")
LIMIT = 64 * 1024**2
ENCODINGS = [["utf-8", "UTF-8"], ["utf-8-sig", "UTF-8 with BOM"], ["utf-16-le", "UTF-16 LE"], ["utf-16-be", "UTF-16 BE"], ["windows-1256", "Arabic (Windows-1256)"], ["windows-1252", "Western (Windows-1252)"], ["iso-8859-6", "Arabic (ISO-8859-6)"]]


def decode(data, encoding=None):
    """Return text, encoding, and line ending. Never drops a byte silently."""
    if encoding:
        found = encoding
        marks = {"utf-16-le": b"\xff\xfe", "utf-16-be": b"\xfe\xff", "utf-8": b"\xef\xbb\xbf"}
        if data.startswith(marks.get(found, b"\0\0\0")):
            data = data[len(marks[found]):]
        try:
            text = data.decode(found)
        except UnicodeDecodeError:
            raise ToolError("The file does not match this encoding.", "الملف لا يتوافق مع هذا الترميز.") from None
    elif data.startswith(b"\xef\xbb\xbf"):
        found, text = "utf-8-sig", data[3:].decode("utf-8", "strict")
    elif data.startswith(b"\xff\xfe"):
        found, text = "utf-16-le", data[2:].decode("utf-16-le", "strict")
    elif data.startswith(b"\xfe\xff"):
        found, text = "utf-16-be", data[2:].decode("utf-16-be", "strict")
    else:
        if data[:4096].count(b"\0") > 8:
            zeros = data[:4096]
            if zeros[1::2].count(0) > len(zeros) * 0.3:
                return decode(data, "utf-16-le")
            raise ToolError("This is not a text file.", "هذا ليس ملفًا نصيًا.")
        try:
            found, text = "utf-8", data.decode("utf-8")
        except UnicodeDecodeError:
            arabic = sum(0xc1 <= b <= 0xed for b in data[:200000])
            latin = sum(b in b"\xe9\xe8\xe0\xe7\xf6\xfc\xe4\xdf\xf1" for b in data[:200000])
            found = "windows-1256" if arabic > latin * 1.6 else "windows-1252"
            text = data.decode(found, "replace")
            if "\ufffd" in text:
                raise ToolError("The encoding of this file is not known. Choose it from the list.", "ترميز الملف غير معروف. اختره من القائمة.")
    ending = "\r\n" if "\r\n" in text else "\n"
    return text, found, ending


@api("text.open")
def open_text(job, path, session, encoding=None, **unused_):
    source = regular_file(path, None, LIMIT)
    text, found, ending = decode(source.read_bytes(), encoding)
    target = Path(session) / f"text-{uuid.uuid4().hex}.txt"
    with open(target, "w", encoding="utf-8", newline="") as output:
        output.write(text.replace("\r\n", "\n").replace("\r", "\n"))
    info = source.stat()
    return dict(path=str(target), encoding=found, crlf=ending == "\r\n", stamp=[info.st_mtime_ns, info.st_size], encodings=ENCODINGS)


@api("text.save")
def save_text(job, staged, target, encoding="utf-8", crlf=True, replace=False, stamp=None, **unused_):
    """Publish text. An update keeps the earlier version beside the file."""
    target = Path(target)
    text = Path(staged).read_text(encoding="utf-8").replace("\r\n", "\n")
    try:
        data = text.replace("\n", "\r\n" if crlf else "\n").encode(encoding)
    except UnicodeEncodeError as error:
        raise ToolError(f"“{text[error.start]}” cannot be saved in this encoding. Choose UTF-8.", f"لا يمكن حفظ «{text[error.start]}» بهذا الترميز. اختر UTF-8.") from None
    data = {"utf-16-le": b"\xff\xfe", "utf-16-be": b"\xfe\xff"}.get(encoding, b"") + data
    stage = target.parent / (".modocs-" + uuid.uuid4().hex)
    try:
        with open(stage, "xb") as output:
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
        if replace and target.exists():
            info = target.stat()
            if stamp and [info.st_mtime_ns, info.st_size] != list(stamp):
                raise ToolError("Another program changed this file. Use Save as.", "عدّل برنامج آخر هذا الملف. استخدم حفظ باسم.")
            backup = target.with_name(target.name + ".previous")
            os.replace(target, backup)
            try:
                move_new(stage, target)
            except OSError:
                os.replace(backup, target)
                raise
        else:
            move_new(stage, target)
    finally:
        stage.unlink(missing_ok=True)
    info = target.stat()
    return dict(stamp=[info.st_mtime_ns, info.st_size])


@api("text.check")
def check(job, staged, kind, **unused_):
    """Check JSON or XML and return a tidy version."""
    text = Path(staged).read_text(encoding="utf-8")
    try:
        if kind == "json":
            tidy = json.dumps(json.loads(text), ensure_ascii=False, indent=2)
        else:
            from lxml import etree
            parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, remove_blank_text=True, huge_tree=False)
            root = etree.fromstring(text.encode("utf-8"), parser)
            tidy = etree.tostring(root.getroottree(), pretty_print=True, encoding="unicode")
    except json.JSONDecodeError as error:
        return dict(valid=False, line=error.lineno, en=f"Line {error.lineno}: {error.msg}", ar=f"خطأ في السطر {error.lineno}")
    except Exception as error:
        line = getattr(error, "lineno", None) or 1
        return dict(valid=False, line=line, en=f"Line {line}: {error}", ar=f"خطأ في السطر {line}")
    Path(staged).write_text(tidy, encoding="utf-8")
    return dict(valid=True)


# Safe rich preview: HTML and Markdown become RTF for the native text box.
# No script, style sheet, form, frame or remote address is ever loaded.

class Rich(HTMLParser):
    SKIP = {"script", "style", "head", "title", "iframe", "object", "embed", "form", "noscript", "template", "svg", "math", "video", "audio"}
    BLOCK = {"p", "div", "section", "article", "blockquote", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "pre", "figure", "figcaption", "dt", "dd", "header", "footer", "main", "nav", "aside", "body"}

    def __init__(self, right=False, picture=None):
        super().__init__(convert_charrefs=True)
        self.right, self.picture = right, picture
        self.out, self.run, self.skip, self.lists = [], [], 0, []
        self.bold = self.italic = self.under = self.strike = self.mono = 0
        self.head, self.pre, self.prefix, self.links = 0, 0, "", []
        self.anchors, self.length = {}, 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in self.SKIP:
            self.skip += tag not in ("embed",)
            return
        if self.skip:
            return
        if attrs.get("id"):
            self.anchors[attrs["id"]] = len(self.out)
        if tag in self.BLOCK:
            self.flush()
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.head = int(tag[1])
        elif tag in ("b", "strong", "th"):
            self.bold += 1
        elif tag in ("i", "em", "cite"):
            self.italic += 1
        elif tag in ("u", "ins", "a"):
            self.under += 1
        elif tag in ("s", "del", "strike"):
            self.strike += 1
        elif tag in ("code", "kbd", "samp"):
            self.mono += 1
        elif tag == "pre":
            self.pre += 1
            self.mono += 1
        elif tag in ("ul", "ol"):
            self.flush()
            self.lists.append([tag, 0])
        elif tag == "li" and self.lists:
            self.lists[-1][1] += 1
            self.prefix = f"{self.lists[-1][1]}. " if self.lists[-1][0] == "ol" else "• "
        elif tag == "br":
            self.run.append(("\\line ", ""))
        elif tag == "hr":
            self.flush()
            self.out.append("\\pard\\qc\\brdrb\\brdrs\\brdrw10\\par ")
        elif tag in ("td", "th"):
            self.text("   ")
        elif tag == "img":
            data = self.picture(attrs.get("src", "")) if self.picture else None
            if data:
                self.flush()
                self.out.append(data)
            elif attrs.get("alt"):
                self.text("[" + attrs["alt"] + "]")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip:
            return
        if tag in self.BLOCK:
            self.flush()
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.head = 0
        elif tag in ("b", "strong", "th"):
            self.bold = max(0, self.bold - 1)
        elif tag in ("i", "em", "cite"):
            self.italic = max(0, self.italic - 1)
        elif tag in ("u", "ins", "a"):
            self.under = max(0, self.under - 1)
        elif tag in ("s", "del", "strike"):
            self.strike = max(0, self.strike - 1)
        elif tag in ("code", "kbd", "samp"):
            self.mono = max(0, self.mono - 1)
        elif tag == "pre":
            self.pre = max(0, self.pre - 1)
            self.mono = max(0, self.mono - 1)
        elif tag in ("ul", "ol") and self.lists:
            self.flush()
            self.lists.pop()

    def handle_data(self, data):
        if not self.skip:
            self.text(data)

    def text(self, data):
        if not self.pre:
            data = re.sub(r"\s+", " ", data)
            if data == " " and not self.run:
                return
        style = ("\\b" if self.bold or self.head else "") + ("\\i" if self.italic else "") + ("\\ul" if self.under else "") + ("\\strike" if self.strike else "") + ("\\f1" if self.mono else "")
        self.run.append((rtf(data), style, data))

    def flush(self):
        plain = "".join(r[2] for r in self.run if len(r) > 2)
        if plain.strip():
            from tool_overlay import rtl
            right = rtl(plain) if re.search(r"\w", plain) else self.right
            size = {0: 23, 1: 40, 2: 32, 3: 28}.get(self.head, 25)
            depth = 360 * max(0, len(self.lists))
            body = "".join("{" + (r[1] if len(r) > 1 else "") + " " + r[0] + "}" if len(r) > 2 else r[0] for r in self.run)
            lead = rtf(self.prefix)
            self.out.append(f"\\pard{'\\rtlpar\\qr' if right else '\\ltrpar\\ql'}{f'\\{"ri" if right else "li"}{depth}' if depth else ''}\\sb{120 if self.head else 40}\\sa90\\fs{size} {lead}{body}\\par ")
            self.length += len(plain)
        if plain.strip() or not self.run:
            self.prefix = "" if plain.strip() else self.prefix
        self.run = []

    def document(self):
        self.flush()
        return "{\\rtf1\\ansi\\ansicpg1252\\deff0{\\fonttbl{\\f0\\fnil Segoe UI;}{\\f1\\fmodern Consolas;}}\\uc1 " + "\n".join(self.out) + "}"


def rtf(text):
    out = []
    for char in text:
        if char in "\\{}":
            out.append("\\" + char)
        elif char == "\n":
            out.append("\\line ")
        elif char == "\t":
            out.append("\\tab ")
        elif ord(char) < 128:
            out.append(char)
        else:
            data = char.encode("utf-16-le")
            for i in range(0, len(data), 2):
                value = int.from_bytes(data[i:i + 2], "little")
                out.append(f"\\u{value - 65536 if value > 32767 else value}?")
    return "".join(out)


def markdown(text):
    """The common part of Markdown. Raw HTML is shown as text."""
    out, lists, table, quote = [], [], [], False

    def span(line):
        codes = []
        line = re.sub(r"`([^`]+)`", lambda m: codes.append(m[1]) or f"\0{len(codes) - 1}\0", line)
        line = escape(line, quote=False)
        line = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"[\1]", line)
        line = re.sub(r"\[([^\]]+)\]\(([^)\s]+)[^)]*\)", r"<u>\1</u>", line)
        line = re.sub(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1", r"<b>\2</b>", line)
        line = re.sub(r"(?<![\w*])([*_])(?=\S)(.+?)(?<=\S)\1(?![\w*])", r"<i>\2</i>", line)
        line = re.sub(r"~~(.+?)~~", r"<s>\1</s>", line)
        return re.sub("\0(\\d+)\0", lambda m: f"<code>{escape(codes[int(m[1])], quote=False)}</code>", line)

    def close():
        while lists:
            out.append(f"</{lists.pop()}>")
        if table:
            out.append("<table>" + "".join("<tr>" + "".join(f"<td>{span(c.strip())}</td>" for c in row) + "</tr>" for row in table) + "</table>")
            table.clear()
    lines = text.replace("\r\n", "\n").split("\n")
    index, para = 0, []

    def paragraph():
        if para:
            out.append("<p>" + "<br>".join(span(x) for x in para) + "</p>")
            para.clear()
    while index < len(lines):
        line = lines[index]
        index += 1
        fence = re.match(r"\s*(```|~~~)", line)
        if fence:
            paragraph()
            close()
            code = []
            while index < len(lines) and not lines[index].strip().startswith(fence[1]):
                code.append(lines[index])
                index += 1
            index += 1
            out.append("<pre>" + escape("\n".join(code), quote=False) + "</pre>")
            continue
        if not line.strip():
            paragraph()
            close()
            continue
        head = re.match(r"(#{1,6})\s+(.*?)\s*#*$", line)
        item = re.match(r"\s*([-*+]|\d+[.)])\s+(.*)", line)
        if head:
            paragraph()
            close()
            out.append(f"<h{len(head[1])}>{span(head[2])}</h{len(head[1])}>")
        elif re.fullmatch(r"\s*([-*_])(\s*\1){2,}\s*", line):
            paragraph()
            close()
            out.append("<hr>")
        elif item:
            paragraph()
            tag = "ol" if item[1][0].isdigit() else "ul"
            if not lists or lists[-1] != tag:
                close()
                lists.append(tag)
                out.append(f"<{tag}>")
            out.append(f"<li>{span(item[2])}</li>")
        elif "|" in line and (table or (index < len(lines) and re.fullmatch(r"\s*\|?[\s:|-]+\|?\s*", lines[index]) and "-" in lines[index])):
            paragraph()
            if not re.fullmatch(r"\s*\|?[\s:|-]+\|?\s*", line):
                table.append(line.strip().strip("|").split("|"))
        elif line.lstrip().startswith(">"):
            paragraph()
            close()
            out.append(f"<blockquote><i>{span(line.lstrip()[1:].strip())}</i></blockquote>")
        else:
            close()
            para.append(line.strip())
    paragraph()
    close()
    return "".join(out)


@api("text.preview")
def preview(job, staged, kind, session, **unused_):
    text = Path(staged).read_text(encoding="utf-8")
    if len(text) > 4_000_000:
        raise ToolError("This file is too long for a preview.", "الملف طويل جدًا للمعاينة.")
    reader = Rich()
    reader.feed(markdown(text) if kind == "markdown" else text)
    target = Path(session) / f"preview-{uuid.uuid4().hex}.rtf"
    target.write_text(reader.document(), encoding="ascii")
    return dict(path=str(target))


# EPUB ------------------------------------------------------------------

class Book:
    def __init__(self, path):
        from lxml import etree
        self.archive = bounded_zip(regular_file(path, (".epub",)))
        names = self.archive.namelist()
        if "META-INF/encryption.xml" in names and b"EncryptedData" in self.archive.read("META-INF/encryption.xml"):
            kinds = re.findall(rb'Algorithm="([^"]+)"', self.archive.read("META-INF/encryption.xml"))
            if any(b"obfuscation" not in k and b"font" not in k.lower() for k in kinds):
                raise ToolError("This book is protected by its publisher (DRM) and cannot be opened here.", "هذا الكتاب محمي من الناشر (DRM) ولا يمكن فتحه هنا.")
        parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, recover=True)
        parse = lambda name: etree.fromstring(self.archive.read(name), parser)
        try:
            root = parse("META-INF/container.xml").find(".//{*}rootfile").get("full-path")
            package = parse(root)
        except (KeyError, AttributeError, etree.XMLSyntaxError):
            raise ToolError("This book is damaged.", "ملف الكتاب تالف.") from None
        self.base = str(PurePosixPath(root).parent)
        title = package.find(".//{*}metadata/{*}title")
        self.title = title.text if title is not None and title.text else Path(path).stem
        author = package.find(".//{*}metadata/{*}creator")
        self.author = author.text if author is not None else ""
        items = {i.get("id"): (self.resolve(self.base, i.get("href")), i.get("properties") or "", i.get("media-type")) for i in package.findall(".//{*}manifest/{*}item")}
        spine = package.find(".//{*}spine")
        self.right = spine.get("page-progression-direction") == "rtl"
        self.files = [items[r.get("idref")][0] for r in spine if r.get("idref") in items and items[r.get("idref")][0] in names]
        if not self.files:
            raise ToolError("This book has no readable pages.", "لا توجد صفحات مقروءة في هذا الكتاب.")
        self.contents = []
        nav = next((i[0] for i in items.values() if "nav" in i[1].split()), None)
        ncx = items.get(spine.get("toc") or "", (None,))[0] or next((i[0] for i in items.values() if i[2] == "application/x-dtbncx+xml"), None)
        try:
            if nav:
                tree = parse(nav)
                toc = next((n for n in tree.iter("{*}nav") if (n.get("{http://www.idpf.org/2007/ops}type") or "toc") == "toc"), None)
                links = [(a.get("href"), "".join(a.itertext()), len([p for p in a.iterancestors("{*}ol")]) - 1) for a in (toc if toc is not None else tree).iter("{*}a")]
                self.add(nav, links)
            elif ncx:
                links = [(p.find("{*}content").get("src"), "".join(p.find("{*}navLabel").itertext()), len(list(p.iterancestors("{*}navPoint")))) for p in parse(ncx).iter("{*}navPoint")]
                self.add(ncx, links)
        except (KeyError, AttributeError, etree.XMLSyntaxError):
            pass
        if not self.contents:
            self.contents = [dict(title=f"{i + 1}", chapter=i, level=0) for i in range(len(self.files))]

    def resolve(self, base, link):
        parts = []
        for part in (PurePosixPath(base) / unquote(urlsplit(link or "").path)).parts:
            if part == "..":
                if parts:
                    parts.pop()
            elif part not in (".", "/"):
                parts.append(part)
        return "/".join(parts)

    def add(self, origin, links):
        for link, title, level in links:
            file = self.resolve(str(PurePosixPath(origin).parent), link)
            if file in self.files and title.strip():
                self.contents.append(dict(title=" ".join(title.split())[:200], chapter=self.files.index(file), level=max(0, level)))

    def picture(self, chapter, link):
        import io
        from PIL import Image
        if ":" in link:
            return None
        name = self.resolve(str(PurePosixPath(chapter).parent), link)
        try:
            with open_picture(io.BytesIO(self.archive.read(name))) as image:
                image.thumbnail((620, 760))
                data = io.BytesIO()
                image.convert("RGB").save(data, "JPEG", quality=82)
                return f"\\pard\\qc{{\\pict\\jpegblip\\picw{image.width}\\pich{image.height}\\picwgoal{image.width * 15}\\pichgoal{image.height * 15} {data.getvalue().hex()}}}\\par "
        except (KeyError, OSError, ValueError):
            return None


@api("book.open")
def open_book(job, path, **unused_):
    book = Book(path)
    try:
        return dict(title=book.title, author=book.author or "", chapters=len(book.files), contents=book.contents[:3000], rtl=book.right)
    finally:
        book.archive.close()


@api("book.chapter")
def chapter(job, path, index, session, **unused_):
    book = Book(path)
    try:
        name = book.files[max(0, min(index, len(book.files) - 1))]
        text = decode(book.archive.read(name))[0]
        reader = Rich(book.right, lambda link: book.picture(name, link))
        reader.feed(text)
        target = Path(session) / f"chapter-{uuid.uuid4().hex}.rtf"
        target.write_text(reader.document(), encoding="ascii")
        return dict(path=str(target), index=index)
    finally:
        book.archive.close()


@op("convert.encoding", "Fix Arabic text encoding", "إصلاح ترميز النص العربي", "Turns unreadable symbols back into Arabic (UTF-8)", "يحوّل الرموز غير المفهومة إلى عربي سليم (UTF-8)",
    TEXT, "same", [param("from", "choice", "Original encoding", "الترميز الأصلي", "auto", choices=[["auto", "Detect", "تلقائي"], *[[e[0], e[1], e[1]] for e in ENCODINGS]])], suffix="UTF-8")
def encoding(job, source, target, p):
    text, _, ending = decode(source.read_bytes(), None if p["from"] == "auto" else p["from"])
    if p["from"] == "auto":
        text = unscramble(text)
    Path(target).write_bytes(b"\xef\xbb\xbf" + text.encode("utf-8"))


def unscramble(text):
    """Undo text whose UTF-8 bytes were once read as a Windows code page."""
    for wrong in ("windows-1256", "windows-1252"):
        try:
            fixed = text.encode(wrong).decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            continue
        count = lambda s: sum("\u0600" <= c <= "\u06ff" for c in s)
        if count(fixed) > 3 and re.search(r"[ØÙطظ][\u0080-\uffff]", text):
            return fixed
    return text
