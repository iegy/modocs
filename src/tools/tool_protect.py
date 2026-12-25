"""Passwords, digital signatures, hidden data and revision comparison."""
import datetime
import difflib
import io
from pathlib import Path
import re
import zipfile

import pikepdf

from toolkit import ToolError, api, bounded_zip, op, param, regular_file, open_picture
from tool_pdf import PDF, open_pdf, pdfium_open, raster, save

OOXML = (".docx", ".xlsx", ".pptx")
PHOTOS = (".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff")
PASSWORD = param("password", "password", "Password", "كلمة السر", "", required=True)


@op("protect.lock", "Lock a PDF with a password", "قفل PDF بكلمة سر", "AES-256. Keep the password: it cannot be recovered", "تشفير AES-256. احتفظ بكلمة السر لأنه لا يمكن استرجاعها",
    PDF, ".pdf", [PASSWORD, param("repeat", "password", "Repeat the password", "أعد كتابة كلمة السر", "", required=True),
                  param("printing", "bool", "Allow printing", "السماح بالطباعة", True, advanced=True),
                  param("copying", "bool", "Allow copying text", "السماح بنسخ النص", True, advanced=True),
                  param("changing", "bool", "Allow changes", "السماح بالتعديل", True, advanced=True)], suffix="locked", secret=True)
def lock(job, source, target, p):
    if p["password"] != p["repeat"]:
        raise ToolError("The two passwords are not the same.", "كلمتا السر غير متطابقتين.")
    import secrets
    limited = not (p["printing"] and p["copying"] and p["changing"])
    allow = pikepdf.Permissions(print_lowres=p["printing"], print_highres=p["printing"], extract=p["copying"], accessibility=True,
                                modify_other=p["changing"], modify_annotation=p["changing"], modify_assembly=p["changing"], modify_form=p["changing"])
    with open_pdf(source) as document:
        save(document, target, encryption=pikepdf.Encryption(user=p["password"], owner=secrets.token_urlsafe(24) if limited else p["password"], R=6, allow=allow))


@op("protect.unlock", "Remove a PDF password", "إزالة كلمة سر PDF", "You need the current password", "تحتاج إلى كلمة السر الحالية",
    PDF, ".pdf", [PASSWORD], suffix="unlocked", secret=True)
def unlock(job, source, target, p):
    try:
        with pikepdf.open(source, password=p["password"]) as document:
            save(document, target, encryption=False)
    except pikepdf.PasswordError:
        raise ToolError("The password is not correct.", "كلمة السر غير صحيحة.") from None


@api("sign.create")
def create_identity(job, target, name, password, email="", **unused):
    """A self-signed certificate protected by the person's password."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    from toolkit import Staged
    if not name.strip() or len(password) < 8:
        raise ToolError("Write your name and a password of 8 characters or more.", "اكتب اسمك وكلمة سر من ٨ أحرف على الأقل.")
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    subject = [x509.NameAttribute(NameOID.COMMON_NAME, name.strip()[:64])]
    if email:
        subject.append(x509.NameAttribute(NameOID.EMAIL_ADDRESS, email))
    who = x509.Name(subject)
    today = datetime.datetime.now(datetime.timezone.utc)
    certificate = (x509.CertificateBuilder().subject_name(who).issuer_name(who).public_key(key.public_key())
                   .serial_number(x509.random_serial_number()).not_valid_before(today - datetime.timedelta(days=1))
                   .not_valid_after(today + datetime.timedelta(days=3650))
                   .add_extension(x509.BasicConstraints(ca=False, path_length=None), True)
                   .add_extension(x509.KeyUsage(True, True, False, False, False, False, False, False, False), True)
                   .sign(key, hashes.SHA256()))
    data = serialization.pkcs12.serialize_key_and_certificates(name.strip().encode(), key, certificate, None,
                                                               serialization.BestAvailableEncryption(password.encode()))
    with Staged(Path(target)) as stage:
        stage.write_bytes(data)
    return dict(fingerprint=certificate.fingerprint(hashes.SHA256()).hex(":").upper())


@op("protect.sign", "Sign a PDF with a certificate", "توقيع PDF بشهادة رقمية", "Readers can see if the file changes after signing", "يكشف أي تغيير في الملف بعد التوقيع",
    PDF, ".pdf", [param("certificate", "file", "Certificate file (.p12 or .pfx)", "ملف الشهادة (‎.p12 أو ‎.pfx)", "", required=True, filter=[".p12", ".pfx"]),
                  PASSWORD, param("reason", "text", "Reason (optional)", "سبب التوقيع (اختياري)", ""),
                  param("visible", "bool", "Show a signature box on the last page", "إظهار مربع التوقيع في آخر صفحة", True)], suffix="signed", secret=True)
def sign(job, source, target, p):
    from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
    from pyhanko.sign import fields, signers
    signer = signers.SimpleSigner.load_pkcs12(str(regular_file(p["certificate"], (".p12", ".pfx"))), passphrase=p["password"].encode())
    if signer is None:
        raise ToolError("The certificate or its password is not correct.", "الشهادة أو كلمة سرها غير صحيحة.")
    name = signer.subject_name
    data = io.BytesIO(source.read_bytes())
    field = "MoDocs-" + datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    writer = IncrementalPdfFileWriter(data, strict=False)
    if writer.prev.encrypted:
        raise ToolError("Remove the password before signing.", "أزل كلمة السر قبل التوقيع.")
    meta = signers.PdfSignatureMetadata(field_name=field, reason=p["reason"] or None, name=name)
    style = picture = None
    if p["visible"]:
        fields.append_signature_field(writer, fields.SigFieldSpec(field, on_page=-1, box=(36, 36, 236, 96)))
        style, picture = stamp_style(name, p["reason"])
    try:
        with open(target, "wb") as output:
            signers.PdfSigner(meta, signer=signer, stamp_style=style).sign_pdf(writer, output=output)
    finally:
        if picture:
            picture.unlink(missing_ok=True)


def stamp_style(name, reason):
    from pyhanko import stamp
    from pyhanko.pdf_utils import content, layout
    import tool_overlay as overlay
    rows = [name, datetime.datetime.now().strftime("%Y-%m-%d %H:%M")] + ([reason] if reason else [])
    layer = overlay.text_layer(200, 60, "\n".join(rows), 6, 4, 11, (20, 40, 90), 188)
    data = io.BytesIO()
    layer.save(data)
    import tempfile
    file = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
    file.write(data.getvalue())
    file.close()
    try:
        background = content.ImportedPdfPage(file.name)
        background.box = layout.BoxConstraints(200, 60)
        style = stamp.StaticStampStyle(border_width=1, background=background, background_opacity=1,
                                       background_layout=layout.SimpleBoxLayoutRule(layout.AxisAlignment.ALIGN_MIN, layout.AxisAlignment.ALIGN_MIN, inner_content_scaling=layout.InnerScaling.NO_SCALING))
        return style, Path(file.name)
    except Exception:
        Path(file.name).unlink(missing_ok=True)
        raise


@op("protect.signatures", "Check digital signatures", "فحص التوقيعات الرقمية", "Shows who signed and whether the file changed", "يوضح من وقّع وهل تغيّر الملف بعد التوقيع",
    PDF, "", mode="report")
def signatures(job, sources, p):
    from pyhanko.pdf_utils.reader import PdfFileReader
    from pyhanko.sign.validation import validate_pdf_signature
    from pyhanko_certvalidator import ValidationContext
    rows = []
    for source in sources:
        with open(source, "rb") as data:
            reader = PdfFileReader(data, strict=False)
            found = list(reader.embedded_signatures)
            if not found:
                rows.append(dict(en=f"{source.name}: no digital signature.", ar=f"{source.name}: لا يوجد توقيع رقمي.", level="info"))
            for item in found:
                status = validate_pdf_signature(item, ValidationContext(trust_roots=[item.signer_cert], allow_fetching=False))
                who = item.signer_cert.subject.native.get("common_name", "?")
                whole = status.intact and status.valid and item.evaluate_signature_coverage().name in ("ENTIRE_FILE",)
                later = status.intact and status.valid and not whole
                mark = item.signer_cert.sha256_fingerprint
                rows.append(dict(level="good" if whole else "warn" if later else "bad",
                                 en=f"{source.name}: signed by “{who}”. " + ("The file has not changed since." if whole else "Content was added after signing." if later else "The signed content was changed."),
                                 ar=f"{source.name}: وقّعه «{who}». " + ("الملف لم يتغير بعد التوقيع." if whole else "أضيف محتوى بعد التوقيع." if later else "المحتوى الموقّع تغيّر."), detail=mark))
    rows.append(dict(level="info", en="The name comes from the certificate itself. Compare the fingerprint with the signer to be sure who it is.",
                     ar="الاسم مأخوذ من الشهادة نفسها. قارن البصمة مع صاحب التوقيع للتأكد من هويته."))
    return dict(rows=rows)


# Mo Privacy Shield -----------------------------------------------------

SENSITIVE = [("email", "Email address", "بريد إلكتروني", re.compile(r"[\w.+-]+@[\w-]+\.[\w.]{2,}")),
             ("phone", "Phone number", "رقم هاتف", re.compile(r"(?<!\d)(?:\+|00)?\d[\d\s().-]{8,16}\d(?!\d)")),
             ("card", "Payment card number", "رقم بطاقة دفع", re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")),
             ("nid", "National ID (Egypt)", "رقم قومي", re.compile(r"(?<!\d)[23]\d{13}(?!\d)")),
             ("iban", "IBAN", "رقم حساب IBAN", re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}\b"))]


def luhn(digits):
    total = 0
    for place, digit in enumerate(reversed(digits)):
        value = int(digit) * (2 if place % 2 else 1)
        total += value - 9 if value > 9 else value
    return total % 10 == 0


def patterns(text):
    from toolkit import DIGITS
    text = text.translate(DIGITS)
    rows, covered = [], []
    for key, en, ar, pattern in sorted(SENSITIVE, key=lambda s: ["nid", "card", "iban", "email", "phone"].index(s[0])):
        found = []
        for match in pattern.finditer(text):
            digits = re.sub(r"\D", "", match[0])
            if key == "card" and (len(set(digits)) < 3 or not luhn(digits)):
                continue
            if any(a < match.end() and match.start() < b for a, b in covered):
                continue
            covered.append(match.span())
            found.append(match[0].strip())
        if found:
            sample = found[0][:3] + "…" + found[0][-2:]
            rows.append(dict(level="warn", kind=key, en=f"{en}: {len(set(found))} (for example {sample})", ar=f"{ar}: {len(set(found))} (مثال {sample})"))
    return rows


def ooxml_parts(source):
    return bounded_zip(source)


def xml(data):
    from lxml import etree
    return etree.fromstring(data, etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False, load_dtd=False))


@op("protect.inspect", "Mo Privacy Shield: what does this file reveal?", "درع الخصوصية: ماذا يكشف هذا الملف؟", "Finds names, comments, hidden content and personal data", "يبحث عن الأسماء والتعليقات والمحتوى المخفي والبيانات الشخصية",
    (*PDF, *OOXML, *PHOTOS), "", mode="report")
def inspect(job, sources, p):
    rows = []
    for index, source in enumerate(sources):
        job.part(index, len(sources))
        found = inspect_file(source)
        for row in found:
            row["en"], row["ar"] = f"{source.name}: {row['en']}", f"{source.name}: {row['ar']}"
        rows += found or [dict(level="good", en=f"{source.name}: nothing found in the checked places.", ar=f"{source.name}: لم يُعثر على شيء في المواضع المفحوصة.")]
    rows.append(dict(level="info", en="This check covers known places in the file. It cannot promise to find every secret.",
                     ar="يفحص هذا الاختبار المواضع المعروفة في الملف، ولا يضمن العثور على كل سر."))
    return dict(rows=rows)


def inspect_file(source):
    ext, rows = source.suffix.lower(), []

    def add(kind, en, ar):
        rows.append(dict(level="warn", kind=kind, en=en, ar=ar))
    if ext == ".pdf":
        with open_pdf(source) as document:
            info = {k[1:]: str(v) for k, v in document.docinfo.items()} if "/Info" in document.trailer else {}
            for key, en, ar in (("Author", "Author", "المؤلف"), ("Creator", "Program", "البرنامج"), ("Title", "Title", "العنوان")):
                if info.get(key):
                    add("metadata", f"{en}: {info[key]}", f"{ar}: {info[key]}")
            if "/Metadata" in document.Root:
                add("metadata", "XMP metadata", "بيانات وصفية XMP")
            notes = sum(1 for page in document.pages for a in page.get("/Annots", []) if str(a.get("/Subtype", "")) not in ("/Link", "/Widget", "/Popup"))
            if notes:
                add("comments", f"Comments and marks: {notes}", f"تعليقات وعلامات: {notes}")
            if len(document.attachments):
                add("attachments", f"Attached files: {len(document.attachments)}", f"ملفات مرفقة: {len(document.attachments)}")
            if "/OCProperties" in document.Root:
                add("layers", "Layers that may be hidden", "طبقات قد تكون مخفية")
            if "/OpenAction" in document.Root or "/JavaScript" in document.Root.get("/Names", {}):
                add("actions", "Automatic actions or scripts", "إجراءات تلقائية أو نصوص برمجية")
        text = pdf_text(source)
    elif ext in OOXML:
        with ooxml_parts(source) as archive:
            names = archive.namelist()
            if "docProps/core.xml" in names:
                for item in xml(archive.read("docProps/core.xml")):
                    tag = item.tag.split("}")[1]
                    if tag in ("creator", "lastModifiedBy") and item.text:
                        en, ar = {"creator": ("Author", "المؤلف"), "lastModifiedBy": ("Last edited by", "آخر من عدّل")}[tag]
                        add("metadata", f"{en}: {item.text}", f"{ar}: {item.text}")
            count = sum(1 for n in names if re.search(r"(comments|threadedComment|persons/)", n) and n.endswith(".xml"))
            if count:
                add("comments", "Comments", "تعليقات")
            body = b"".join(archive.read(n) for n in names if re.fullmatch(r"(word/(document|header\d*|footer\d*)|xl/workbook|ppt/presentation)\.xml", n))
            if b"<w:ins " in body or b"<w:del " in body:
                add("changes", "Tracked changes with names and dates", "تعديلات متعقبة بالأسماء والتواريخ")
            if b"<w:vanish" in body or b'state="hidden"' in body or b'state="veryHidden"' in body:
                add("hidden", "Hidden text or sheets", "نص أو أوراق مخفية")
            if any(n.startswith("ppt/slides/") and n.endswith(".xml") and b'show="0"' in archive.read(n)[:600] for n in names):
                add("hidden", "Hidden slides", "شرائح مخفية")
            if any("notesSlide" in n for n in names):
                add("notes", "Speaker notes", "ملاحظات المتحدث")
            text = " ".join("".join(xml(archive.read(n)).itertext()) for n in names
                            if re.fullmatch(r"(word/document|xl/sharedStrings|ppt/slides/slide\d+)\.xml", n))
    else:
        from PIL import Image
        with open_picture(source) as image:
            exif = image.getexif()
            if exif.get_ifd(0x8825):
                add("location", "The place where the photo was taken", "مكان التقاط الصورة")
            if exif.get(0x010F) or exif.get(0x0110):
                device = f"{exif.get(0x010F, '')} {exif.get(0x0110, '')}".strip()
                add("metadata", f"Camera: {device}", f"الكاميرا: {device}")
            if exif.get(0x0132) or exif.get_ifd(0x8769).get(0x9003):
                add("metadata", "Date and time of the photo", "تاريخ ووقت التقاط الصورة")
            if image.info.get("xmp") or image.info.get("XML:com.adobe.xmp") or image.info.get("photoshop"):
                add("metadata", "Editing information", "بيانات برنامج التحرير")
        text = ""
    return rows + patterns(text)


def pdf_text(source, limit=2_000_000):
    from pdf_view import read_text
    parts, size = [], 0
    with pdfium_open(source) as document:
        for index in range(len(document)):
            page = document[index]
            parts.append(read_text(page))
            page.close()
            size += len(parts[-1])
            if size > limit:
                break
    return "\n".join(parts)


@op("protect.clean", "Remove hidden information", "حذف المعلومات المخفية", "Makes a clean copy without names, comments or photo location", "نسخة نظيفة بدون أسماء أو تعليقات أو موقع الصورة",
    (*PDF, *OOXML, *PHOTOS), "same", [param("comments", "bool", "Remove comments", "حذف التعليقات", True), param("attachments", "bool", "Remove attached files (PDF)", "حذف الملفات المرفقة (PDF)", True)], suffix="clean")
def clean(job, source, target, p):
    ext = source.suffix.lower()
    if ext == ".pdf":
        with open_pdf(source) as document:
            for key in ("/Metadata", "/PieceInfo", "/OpenAction", "/AA"):
                if key in document.Root:
                    del document.Root[key]
            if "/Info" in document.trailer:
                del document.trailer.Info
            names = document.Root.get("/Names")
            if names is not None:
                for key in ("/JavaScript", *(["/EmbeddedFiles"] if p["attachments"] else [])):
                    if key in names:
                        del names[key]
            if p["attachments"] and "/AF" in document.Root:
                del document.Root.AF
            for page in document.pages:
                for key in ("/Metadata", "/PieceInfo", "/Thumb", "/AA"):
                    if key in page:
                        del page[key]
                if p["comments"] and "/Annots" in page:
                    page.Annots = pikepdf.Array([a for a in page.Annots if str(a.get("/Subtype", "")) in ("/Link", "/Widget")])
            for item in document.objects:
                if isinstance(item, pikepdf.Stream) and "/Metadata" in item:
                    del item["/Metadata"]
            save(document, target, fix_metadata_version=False)
    elif ext in OOXML:
        clean_ooxml(source, target, p["comments"])
    else:
        from PIL import Image, ImageOps
        with open_picture(source) as image:
            kind, icc = image.format, image.info.get("icc_profile")
            plain = ImageOps.exif_transpose(image)
            plain.info = {}
            keep = dict(icc_profile=icc) if icc else {}
            if kind == "JPEG":
                keep.update(quality=95, subsampling=0)
            elif kind == "WEBP":
                keep.update(quality=95)
            plain.save(target, kind, exif=b"", **keep) if kind in ("JPEG", "WEBP") else plain.save(target, kind, **keep)
    left = [r for r in inspect_file(target) if r.get("kind") in ("metadata", "location", "actions", *(["comments", "changes"] if p["comments"] and ext == ".pdf" else []))]
    if left:
        raise ToolError("Some information could not be removed, so no file was written: " + left[0]["en"],
                        "تعذر حذف بعض المعلومات، لذلك لم يُحفظ أي ملف: " + left[0]["ar"])


def clean_ooxml(source, target, comments):
    from lxml import etree
    word = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    dropped = set()
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as new:
        for name in old.namelist():
            if name.startswith("docProps/custom") or name.startswith("docProps/thumbnail"):
                dropped.add(name)
            if comments and re.search(r"word/(comments\w*|people)\.xml$|word/_rels/comments", name):
                dropped.add(name)
        for item in old.infolist():
            name, data = item.filename, None
            if name in dropped or item.is_dir():
                continue
            data = old.read(item)
            if name == "docProps/core.xml":
                root = xml(data)
                for child in list(root):
                    if child.tag.split("}")[1] in ("creator", "lastModifiedBy", "keywords", "description", "category", "contentStatus", "subject", "lastPrinted"):
                        root.remove(child)
                data = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
            elif name == "docProps/app.xml":
                root = xml(data)
                for child in list(root):
                    if child.tag.split("}")[1] in ("Manager", "Company", "Template", "HyperlinkBase"):
                        root.remove(child)
                data = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
            elif name == "[Content_Types].xml" or name.endswith(".rels"):
                root = xml(data)
                base = name.replace("_rels/", "").rsplit("/", 1)[0] if "/" in name.replace("_rels/", "") else ""
                for child in list(root):
                    part = child.get("PartName", "").lstrip("/")
                    link = child.get("Target", "")
                    full = link.lstrip("/") if link.startswith("/") else (base + "/" + link).lstrip("/")
                    if part in dropped or full in dropped:
                        root.remove(child)
                data = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
            elif re.fullmatch(r"word/(document|header\d*|footer\d*|footnotes|endnotes)\.xml", name):
                root = xml(data)
                for child in list(root.iter()):
                    if not isinstance(child.tag, str):
                        continue
                    if comments and child.tag in (word + "commentRangeStart", word + "commentRangeEnd", word + "commentReference"):
                        child.getparent().remove(child)
                        continue
                    for key in list(child.attrib):
                        if key.startswith(word + "rsid"):
                            del child.attrib[key]
                        elif key == word + "author":
                            child.set(key, "Author")
                data = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
            info = zipfile.ZipInfo(name, (2000, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            new.writestr(info, data)


# Mo Smart Compare ------------------------------------------------------

def paragraphs(source):
    ext = source.suffix.lower()
    if ext == ".pdf":
        return [" ".join(line.split()) for line in pdf_text(source).splitlines() if line.strip()]
    if ext == ".docx":
        word = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        with ooxml_parts(source) as archive:
            root = xml(archive.read("word/document.xml"))
        rows = ["".join(t.text or "" for t in para.iter(word + "t")) for para in root.iter(word + "p")]
        return [" ".join(r.split()) for r in rows if r.strip()]
    if ext == ".xlsx":
        return cells(source)
    if ext not in (".txt", ".md", ".html", ".htm", ".json", ".xml", ".csv", ".tsv", ".log", ".ini"):
        from tool_files import words
        return [" ".join(line.split()) for line in words(source).splitlines() if line.strip()]
    from tool_text import decode
    return [line.rstrip() for line in decode(source.read_bytes())[0].splitlines()]


def cells(source):
    """Every filled cell as “Sheet!A1 = value”, with its formula when it has one."""
    main = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    rows = []
    with ooxml_parts(source) as archive:
        names = set(archive.namelist())
        shared = []
        if "xl/sharedStrings.xml" in names:
            shared = ["".join(t.text or "" for t in item.iter(main + "t")) for item in xml(archive.read("xl/sharedStrings.xml")).iter(main + "si")]
        links = {r.get("Id"): r.get("Target") for r in xml(archive.read("xl/_rels/workbook.xml.rels"))}
        for sheet in xml(archive.read("xl/workbook.xml")).iter(main + "sheet"):
            target = links.get(sheet.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"), "")
            part = target.lstrip("/") if target.startswith("/") else "xl/" + target
            if part not in names:
                continue
            for cell in xml(archive.read(part)).iter(main + "c"):
                value, formula = cell.findtext(main + "v"), cell.findtext(main + "f")
                if cell.get("t") == "s" and value:
                    value = shared[int(value)]
                elif cell.get("t") == "inlineStr":
                    value = "".join(t.text or "" for t in cell.iter(main + "t"))
                if value or formula:
                    rows.append(f"{sheet.get('name')}!{cell.get('r')} = {value or ''}" + (f"  (={formula})" if formula else ""))
    return rows


@api("compare.run")
def compare(job, first, second, session, visual=True, **unused):
    """Text changes in order, plus pages whose look changed."""
    kinds = (".pdf", ".docx", ".xlsx", ".pptx", ".odt", ".odp", ".tmo", ".txt", ".md", ".html", ".htm", ".json", ".xml", ".csv", ".tsv", ".log", ".ini")
    one, two = regular_file(first, kinds), regular_file(second, kinds)
    if one.suffix.lower() != two.suffix.lower():
        raise ToolError("Choose two files of the same type.", "اختر ملفين من نفس النوع.")
    old, new = paragraphs(one), paragraphs(two)
    changes, added, removed = [], 0, 0
    for kind, a, b, c, d in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if kind == "equal":
            continue
        before, after = "\n".join(old[a:b]), "\n".join(new[c:d])
        pieces = []
        left, right = re.findall(r"\s+|\S+", before), re.findall(r"\s+|\S+", after)
        for change, i, j, k, m in difflib.SequenceMatcher(None, left, right, autojunk=False).get_opcodes():
            if change == "equal":
                pieces.append(["same", "".join(left[i:j])])
                continue
            if j > i:
                pieces.append(["del", "".join(left[i:j])])
                removed += sum(1 for w in left[i:j] if w.strip())
            if m > k:
                pieces.append(["add", "".join(right[k:m])])
                added += sum(1 for w in right[k:m] if w.strip())
        changes.append(dict(kind=kind, line=c + 1, pieces=pieces))
        if len(changes) >= 2000:
            break
    pages = compare_look(job, one, two, session) if visual and one.suffix.lower() == ".pdf" else []
    return dict(changes=changes, added=added, removed=removed, pages=pages, same=not changes and not pages)


def compare_look(job, one, two, session):
    from PIL import Image, ImageChops
    rows = []
    with pdfium_open(one) as a, pdfium_open(two) as b:
        for index in range(max(len(a), len(b))):
            job.step(index / max(len(a), len(b)))
            if index >= len(a) or index >= len(b):
                rows.append(dict(page=index + 1, only="second" if index >= len(a) else "first"))
                continue
            left, right = raster(a, index, 72), raster(b, index, 72)
            if left.size != right.size:
                right = right.resize(left.size)
            mask = ImageChops.difference(left, right).convert("L").point(lambda v: 255 if v > 40 else 0)
            box = mask.getbbox()
            if not box or mask.histogram()[255] < 6:
                continue
            tint = Image.new("RGB", left.size, (230, 60, 60))
            shown = Image.composite(Image.blend(right, tint, 0.6), right, mask.resize((max(1, left.width // 3), max(1, left.height // 3))).resize(left.size).point(lambda v: 255 if v else 0))
            file = Path(session) / f"compare-{index}.bmp"
            shown.save(file)
            rows.append(dict(page=index + 1, area=list(box), picture=str(file), share=round(mask.histogram()[255] * 100 / (left.width * left.height), 2)))
            if len(rows) >= 200:
                break
    return rows
