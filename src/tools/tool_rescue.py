"""Mo Rescue: read what survives in a damaged file. The original is only read."""
import io
from pathlib import Path
import re
import struct
import zipfile
import zlib

from toolkit import ToolError, op, safe_name, open_picture

LIMIT = 512 * 1024**2


@op("file.rescue", "Rescue a damaged file", "إنقاذ ملف تالف", "Word, Excel, PowerPoint, PDF, ZIP and pictures. Recovers what is still readable", "وورد وإكسل وباوربوينت وPDF وZIP والصور. يستعيد ما زال مقروءًا",
    (".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".zip", ".pdf", ".jpg", ".jpeg", ".png"), "", mode="folder", suffix="rescued")
def rescue(job, source, folder, p):
    data = source.read_bytes()
    if len(data) > LIMIT:
        raise ToolError("The file is too large to rescue here.", "الملف أكبر من المسموح لهذه الأداة.")
    ext = source.suffix.lower()
    if ext == ".pdf":
        report = rescue_pdf(job, data, folder, source.stem)
    elif ext in (".jpg", ".jpeg", ".png"):
        report = rescue_picture(data, folder, source.stem)
    else:
        report = rescue_package(job, data, folder, source)
    lines = [f"MoDocs — Mo Rescue\n{source.name}\n"] + [f"• {en}\n  {ar}" for en, ar in report]
    (folder / "Report - تقرير.txt").write_text("\n".join(lines) + "\n", encoding="utf-8-sig", newline="\r\n")
    return dict(en=report[0][0], ar=report[0][1])


def rebuild_pdf(data):
    """Write surviving objects out plainly with a new index. Modern PDFs keep the index and the page list in
    compressed objects near the end, so a file that was cut short otherwise looks empty."""
    if b"/Encrypt" in data:
        return None
    objects, room = {}, LIMIT
    for match in re.finditer(rb"(?<![0-9])(\d{1,7})\s+(\d{1,5})\s+obj\b", data):
        end = data.find(b"endobj", match.end())
        body = data[match.end():end if end > 0 else len(data)].strip()
        group = re.search(rb"/Type\s*/ObjStm\b", body[:2000])
        if b"stream" in body and b"endstream" not in body and not group:
            continue
        if re.search(rb"/Type\s*/XRef\b", body[:2000]):
            continue
        if not group:
            objects[int(match[1])] = body
            continue
        head, stream = body.split(b"stream", 1)
        count, first = re.search(rb"/N\s+(\d+)", head), re.search(rb"/First\s+(\d+)", head)
        try:
            engine = zlib.decompressobj()
            packed = engine.decompress(stream.lstrip(b"\r\n"), room)
        except zlib.error:
            continue
        room -= len(packed)
        if room <= 0 or engine.unconsumed_tail:
            raise ToolError("The file expands to an unsafe size.", "حجم الملف بعد فك الضغط غير آمن.")
        if not count or not first or int(first[1]) > len(packed):
            continue
        numbers = [int(n) for n in packed[:int(first[1])].split() if n.isdigit()][:2 * int(count[1])]
        places = sorted(zip(numbers[1::2], numbers[::2]))
        for (at, number), following in zip(places, [p[0] for p in places[1:]] + [len(packed)]):
            if engine.eof or int(first[1]) + following < len(packed):  # the last one may be cut in half
                objects[number] = packed[int(first[1]) + at:int(first[1]) + following].strip()
    root = next((n for n, b in objects.items() if re.search(rb"/Type\s*/Catalog\b", b)), None)
    listed = root is not None and any(re.search(rb"/Type\s*/Pages\b", b) for b in objects.values())
    if not listed:
        kids = [n for n, b in sorted(objects.items()) if re.search(rb"/Type\s*/Page\b", b)]
        if not kids:
            return None
        parent, root = max(objects) + 1, max(objects) + 2
        objects[parent] = b"<</Type/Pages/Count %d/Kids[%s]>>" % (len(kids), b" ".join(b"%d 0 R" % n for n in kids))
        objects[root] = b"<</Type/Catalog/Pages %d 0 R>>" % parent
    out, places = bytearray(b"%PDF-1.7\n"), {}
    for number, body in sorted(objects.items()):
        places[number] = len(out)
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    index = len(out)
    out += b"xref\n0 1\n0000000000 65535 f \n" + b"".join(b"%d 1\n%010d 00000 n \n" % (n, at) for n, at in places.items())
    out += b"trailer\n<</Size %d/Root %d 0 R>>\nstartxref\n%d\n%%%%EOF\n" % (max(objects) + 1, root, index)
    return bytes(out)


def rescue_pdf(job, data, folder, stem, rebuilt=False):
    import pikepdf
    from tool_pdf import pdfium_open, save
    from pdf_view import read_text
    start = data.find(b"%PDF-")
    if start < 0:
        data = b"%PDF-1.7\n" + data
    elif start:
        data = data[start:]
    report, target = [], folder / f"{safe_name(stem)} - rescued.pdf"
    try:
        with pikepdf.open(io.BytesIO(data), attempt_recovery=True, suppress_warnings=True) as document:
            result, lost = pikepdf.new(), 0
            for index in range(len(document.pages)):
                job.step(index / max(1, len(document.pages)))
                try:
                    page = document.pages[index]
                    page.contents_coalesce()
                    result.pages.append(page)
                except (pikepdf.PdfError, ValueError, TypeError, AttributeError):
                    lost += 1
            if not len(result.pages):
                raise pikepdf.PdfError("no pages")
            save(result, target)
            report.append((f"Pages recovered: {len(result.pages)}." + (f" Could not be read: {lost}." if lost else "")
                           + (" The end of the file is missing, so check the pages for lost text or pictures." if rebuilt else ""),
                           f"الصفحات المسترجعة: {len(result.pages)}." + (f" صفحات تعذرت قراءتها: {lost}." if lost else "")
                           + (" نهاية الملف مفقودة، فراجع الصفحات للتأكد من عدم ضياع نص أو صور." if rebuilt else "")))
        with pdfium_open(target) as check:
            text = []
            for index in range(len(check)):
                page = check[index]
                text.append(read_text(page))
                page.close()
        if "".join(text).strip():
            (folder / "Text - النص.txt").write_text("\n\n".join(text), encoding="utf-8-sig", newline="\r\n")
        return report
    except (pikepdf.PdfError, ToolError):
        target.unlink(missing_ok=True)
    again = None if rebuilt else rebuild_pdf(data)
    if again:
        return rescue_pdf(job, again, folder, stem, True)
    pieces = []
    for match in re.finditer(rb"stream\r?\n", data):
        try:
            raw = zlib.decompressobj().decompress(data[match.end():], 20 * 1024**2)
        except zlib.error:
            continue
        pieces += [t.decode("latin-1") for t in re.findall(rb"\(((?:[^()\\]|\\.)*)\)\s*T[jJ]", raw)]
    if not pieces:
        raise ToolError("Nothing readable was left in this PDF.", "لم يتبق أي محتوى مقروء في هذا الملف.")
    (folder / "Text - النص.txt").write_text("\n".join(pieces), encoding="utf-8-sig", newline="\r\n")
    return [("The pages could not be rebuilt. Only some text was found.", "تعذر إعادة بناء الصفحات. تم العثور على بعض النصوص فقط.")]


def rescue_picture(data, folder, stem):
    from PIL import Image, ImageFile
    ImageFile.LOAD_TRUNCATED_IMAGES = True
    try:
        start = max(data.find(b"\xff\xd8\xff"), 0) if b"\x89PNG" not in data[:16] else 0
        image = open_picture(io.BytesIO(data[start:]))
        if image.width * image.height > 120_000_000:
            raise ToolError("The picture is too large.", "الصورة كبيرة جدًا.")
        image.load()
        image.convert("RGB").save(folder / f"{safe_name(stem)} - rescued.png")
    except (OSError, SyntaxError, ValueError):
        raise ToolError("Nothing readable was left in this picture.", "لم يتبق أي محتوى مقروء في هذه الصورة.") from None
    finally:
        ImageFile.LOAD_TRUNCATED_IMAGES = False
    return [("The readable part of the picture was saved. Missing parts are grey.", "تم حفظ الجزء المقروء من الصورة. الأجزاء المفقودة تظهر رمادية.")]


def members(job, data):
    """Walk local file headers; the central directory may be gone."""
    place, found, total = 0, {}, 0
    while True:
        place = data.find(b"PK\x03\x04", place)
        if place < 0 or place + 30 > len(data) or len(found) > 20000:
            return found
        job.step(place / len(data))
        flags, method, _, _, crc, packed, size, name_len, extra_len = struct.unpack("<HHHHIIIHH", data[place + 6:place + 30])
        name = data[place + 30:place + 30 + name_len]
        begin = place + 30 + name_len + extra_len
        place += 4
        try:
            name = name.decode("utf-8" if flags & 0x800 else "cp437")
        except UnicodeDecodeError:
            name = name.decode("latin-1")
        if not name or name.endswith("/") or name_len > 1024 or flags & 1 or method not in (0, 8):
            continue
        complete = False
        if method == 8:
            engine, out = zlib.decompressobj(-15), bytearray()
            for offset in range(begin, len(data), 65536):
                try:
                    out += engine.decompress(data[offset:offset + 65536], 128 * 1024**2 - len(out))
                except zlib.error:
                    break
                if engine.eof or len(out) >= 128 * 1024**2:
                    complete = engine.eof
                    break
            content = bytes(out)
        else:
            end = begin + packed if packed else data.find(b"PK\x03\x04", begin)
            content = data[begin:end if end > 0 else len(data)]
            complete = bool(packed) and end <= len(data)
        if complete and crc and not flags & 8:
            complete = zlib.crc32(content) == crc
        total += len(content)
        if total > LIMIT:
            raise ToolError("The file expands to an unsafe size.", "حجم الملف بعد فك الضغط غير آمن.")
        if name not in found or (complete and not found[name][1]):
            found[name] = (content, complete)


def rescue_package(job, data, folder, source):
    found = members(job, data)
    if not found:
        raise ToolError("Nothing readable was left in this file.", "لم يتبق أي محتوى مقروء في هذا الملف.")
    broken = [n for n, (_, ok) in found.items() if not ok]
    ext = source.suffix.lower()
    report = []
    if ext == ".zip":
        saved = 0
        for name, (content, ok) in found.items():
            parts = [safe_name(p) for p in name.replace("\\", "/").split("/") if p not in ("", ".", "..")]
            if not parts:
                continue
            target = folder.joinpath("Files", *parts)
            if not ok:
                target = target.with_name("damaged - " + target.name)
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                target.write_bytes(content)
                saved += 1
        return [(f"Recovered {saved} files; {len(broken)} of them are incomplete.", f"تم استرجاع {saved} ملف، منها {len(broken)} غير مكتمل.")]
    from lxml import etree
    parser = lambda: etree.XMLParser(recover=True, resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False)
    fixed, text = {}, []
    for name, (content, ok) in found.items():
        if name.endswith((".xml", ".rels")):
            try:
                root = etree.fromstring(content, parser())
            except etree.XMLSyntaxError:
                root = None
            if root is None:
                continue
            if not ok:
                content = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
            if re.fullmatch(r"(word/document|xl/sharedStrings|xl/worksheets/sheet\d+|ppt/slides/slide\d+|content)\.xml", name):
                rows = []
                for node in root.iter():
                    if isinstance(node.tag, str) and node.tag.split("}")[-1] in ("p", "h", "si", "row"):
                        line = "".join(t for t in node.itertext())
                        if line.strip():
                            rows.append(line)
                if rows and not name.startswith("xl/worksheets"):
                    text.append("\n".join(rows))
        elif not ok:
            media = folder / "Media"
            media.mkdir(exist_ok=True)
            (media / ("damaged - " + safe_name(Path(name).name))).write_bytes(content)
            continue
        fixed[name] = content
    main = {".docx": "word/document.xml", ".xlsx": "xl/workbook.xml", ".pptx": "ppt/presentation.xml", ".odt": "content.xml", ".ods": "content.xml", ".odp": "content.xml"}[ext]
    target = folder / f"{safe_name(source.stem)} - rescued{ext}"
    if main in fixed and rebuild(fixed, target, ext):
        report.append((f"A repaired copy was made. {len(broken)} damaged parts were repaired or left out. Check it before relying on it.",
                       f"تم إنشاء نسخة مصلّحة. {len(broken)} جزء تالف تم إصلاحه أو استبعاده. راجعها قبل الاعتماد عليها."))
    if text:
        (folder / "Text - النص.txt").write_text("\n\n".join(text), encoding="utf-8-sig", newline="\r\n")
        report.append(("The readable text was saved separately.", "تم حفظ النص المقروء في ملف منفصل."))
    pictures = {n: c for n, c in fixed.items() if re.search(r"(^|/)(media|Pictures)/", n)}
    for name, content in pictures.items():
        media = folder / "Media"
        media.mkdir(exist_ok=True)
        file = media / safe_name(Path(name).name)
        if not file.exists():
            file.write_bytes(content)
    if pictures:
        report.append((f"{len(pictures)} pictures were saved.", f"تم حفظ {len(pictures)} صورة."))
    if not report:
        raise ToolError("Nothing readable was left in this file.", "لم يتبق أي محتوى مقروء في هذا الملف.")
    return report


def rebuild(parts, target, ext):
    """Write a package whose types and links refer only to parts that exist."""
    from lxml import etree
    if ext in (".docx", ".xlsx", ".pptx"):
        types = "[Content_Types].xml"
        space = "http://schemas.openxmlformats.org/package/2006/content-types"
        if types not in parts:
            kind = {".docx": ("wordprocessingml.document.main", "word/document.xml"), ".xlsx": ("spreadsheetml.sheet.main", "xl/workbook.xml"), ".pptx": ("presentationml.presentation.main", "ppt/presentation.xml")}[ext]
            rows = f'<Override PartName="/{kind[1]}" ContentType="application/vnd.openxmlformats-officedocument.{kind[0]}+xml"/>'
            for name in parts:
                for pattern, what in ((r"word/styles\.xml", "wordprocessingml.styles"), (r"word/numbering\.xml", "wordprocessingml.numbering"), (r"xl/worksheets/sheet\d+\.xml", "spreadsheetml.worksheet"),
                                      (r"xl/sharedStrings\.xml", "spreadsheetml.sharedStrings"), (r"xl/styles\.xml", "spreadsheetml.styles"), (r"ppt/slides/slide\d+\.xml", "presentationml.slide"),
                                      (r"ppt/slideLayouts/\w+\.xml", "presentationml.slideLayout"), (r"ppt/slideMasters/\w+\.xml", "presentationml.slideMaster"), (r"ppt/theme/\w+\.xml", "theme")):
                    if re.fullmatch(pattern, name):
                        rows += f'<Override PartName="/{name}" ContentType="application/vnd.openxmlformats-officedocument.{what}+xml"/>'
            parts[types] = f'<?xml version="1.0" encoding="UTF-8"?><Types xmlns="{space}"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/><Default Extension="jpeg" ContentType="image/jpeg"/><Default Extension="jpg" ContentType="image/jpeg"/>{rows}</Types>'.encode()
        if "_rels/.rels" not in parts:
            main = {".docx": "word/document.xml", ".xlsx": "xl/workbook.xml", ".pptx": "ppt/presentation.xml"}[ext]
            parts["_rels/.rels"] = f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="{main}"/></Relationships>'.encode()
        for name in list(parts):
            if name == types or name.endswith(".rels"):
                root = etree.fromstring(parts[name], etree.XMLParser(recover=True, resolve_entities=False, no_network=True))
                base = Path(name.replace("_rels/", "")).parent.as_posix() if name != types else ""
                for child in list(root):
                    if child.get("TargetMode") == "External":
                        continue
                    part = child.get("PartName", "").lstrip("/")
                    link = child.get("Target")
                    if link:
                        import posixpath
                        part = link.lstrip("/") if link.startswith("/") else posixpath.normpath(posixpath.join(base, link))
                    if part and part not in parts:
                        root.remove(child)
                parts[name] = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
    first = ["mimetype"] if "mimetype" in parts else ["[Content_Types].xml"] if "[Content_Types].xml" in parts else []
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as package:
        for name in first + [n for n in parts if n not in first]:
            package.writestr(name, parts[name], zipfile.ZIP_STORED if name == "mimetype" else zipfile.ZIP_DEFLATED)
    return True
