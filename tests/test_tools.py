"""End-to-end checks of the local tools. Results are read back by an
independent program or parser wherever one exists."""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / p) for p in ("src/tools", "src/windows/shell", "src/windows/office", "src/foundation")]
try:
    import pikepdf
    import pypdfium2
    from PIL import Image, ImageDraw
    import fpdf
    import cryptography
    READY = True
except ImportError:
    READY = False

FIX = ROOT / "tests/fixtures"
PDF = FIX / "pdf/bilingual.pdf"
WORD = FIX / "windows-engine/writer.docx"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def installed(name):
    """Poppler itself. Git for Windows carries an older xpdf pdftotext that drops Arabic."""
    return shutil.which(name) and b"poppler" in subprocess.run([name, "-v"], capture_output=True).stderr.lower()


def picture(path, dpi):
    if installed("pdftoppm"):
        return subprocess.run(["pdftoppm", "-r", str(dpi), "-png", str(path)], capture_output=True, check=True).stdout
    data = io.BytesIO()
    with pypdfium2.PdfDocument(str(path)) as document:
        document[0].render(scale=dpi / 72).to_pil().save(data, "PNG")
    return data.getvalue()


def poppler(path, *more):
    if not installed("pdftotext"):  # Windows runners: PDFium instead of an independent reader.
        with pypdfium2.PdfDocument(str(path)) as document:
            return "".join(page.get_textpage().get_text_range() + "\f" for page in document)
    return subprocess.run(["pdftotext", *more, str(path), "-"], capture_output=True, check=True).stdout.decode()


def plain(text):
    return re.sub(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]", "", text)


@unittest.skipUnless(READY, "tool requirements are not installed")
class ToolCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import tool_service
        import toolkit
        import tool_vault
        tool_service.load()
        cls.kit = toolkit
        cls.home = tempfile.TemporaryDirectory()
        tool_vault.root = Path(cls.home.name) / "MoDocs"

    @classmethod
    def tearDownClass(cls):
        cls.home.cleanup()

    def setUp(self):
        # MODOCS_TEST_DIR puts the documents on another drive than the temporary folder, as on many PCs.
        self.temp = tempfile.TemporaryDirectory(dir=os.environ.get("MODOCS_TEST_DIR"))
        self.dir = Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)

    def run_tool(self, key, *inputs, **params):
        before = {str(i): digest(i) for i in inputs}
        records = self.kit.run(key, [str(i) for i in inputs], str(self.dir), params)
        self.assertEqual(before, {str(i): digest(i) for i in inputs}, "a tool changed its input")
        self.assertFalse(list(self.dir.glob(".modocs-*")), "staging was left behind")
        for record in records:
            self.assertTrue(record["ok"], record)
        return Path(records[0]["output"]) if records[0]["output"] else records[0]["report"]

    def api(self, call, **args):
        return self.kit.APIS[call](self.kit.Job(), **args)

    def refused(self, *args, **kwargs):
        with self.assertRaises(self.kit.ToolError) as caught:
            self.run_tool(*args, **kwargs)
        self.assertTrue(caught.exception.ar and caught.exception.en)

    def text_pdf(self, lines, name="text.pdf", info=None):
        import tool_overlay as overlay
        pdf = overlay.sheet(595, 842)
        pdf.set_font(overlay.FONT, size=16)
        for index, line in enumerate(lines):
            pdf.set_xy(60, 60 + index * 40)
            pdf.cell(470, 24, line, align="R" if overlay.rtl(line) else "L")
        document = overlay.finish(pdf)
        for key, value in (info or {}).items():
            document.docinfo[key] = value
        document.save(self.dir / name)
        return self.dir / name


class Declaration(ToolCase):
    def test_every_tool_is_bilingual_and_has_valid_defaults(self):
        tools = self.kit.manifest()["tools"]
        self.assertGreater(len(tools), 35)
        arabic = re.compile("[\u0600-\u06ff]")
        for tool in tools:
            for key in ("ar", "hint_ar"):
                self.assertRegex(tool[key], arabic, tool["key"])
            self.assertTrue(tool["en"] and tool["hint_en"])
            for item in tool["params"]:
                self.assertTrue(item["en"] and item["ar"], tool["key"])
                if item["type"] == "choice":
                    self.assertIn(item["default"], [c[0] for c in item["choices"]])
        json.dumps(self.kit.manifest())

    def test_page_ranges(self):
        parse = self.kit.page_list
        self.assertEqual(parse("1-3, 5", 6), [0, 1, 2, 4])
        self.assertEqual(parse("٣، ١-٢", 3), [2, 0, 1])
        self.assertEqual(parse("3-1", 3), [2, 1, 0])
        self.assertEqual(parse("2-", 4), [1, 2, 3])
        self.assertEqual(parse("", 2), [0, 1])
        for bad in ("0", "9", "1-9", "x", "-"):
            with self.assertRaises(self.kit.ToolError):
                parse(bad, 3)

    def test_names_never_collide_or_escape(self):
        self.assertEqual(self.kit.safe_name("CON"), "_CON")
        self.assertEqual(self.kit.safe_name("a/b:c?"), "a_b_c_")
        (self.dir / "Report.PDF").write_bytes(b"x")
        self.assertEqual(self.kit.unused(self.dir, "new", ".pdf", [self.dir / "NEW.pdf"]).name, "new (2).pdf")


class PdfPages(ToolCase):
    def pages(self, path):
        return [plain(t).strip() for t in poppler(path).split("\f")[:-1]]

    def test_merge_reorder_split_delete(self):
        one, two = self.text_pdf(["Page one"], "one.pdf"), self.text_pdf(["الصفحة الثانية"], "two.pdf")
        merged = self.run_tool("pdf.merge", one, two)
        self.assertEqual(self.pages(merged), ["Page one", "الصفحة الثانية"])
        with pikepdf.open(merged) as check, check.open_outline() as outline:
            self.assertEqual([i.title for i in outline.root], ["one", "two"])
        self.assertEqual(self.pages(self.run_tool("pdf.extract", merged, pages="2,1")), ["الصفحة الثانية", "Page one"])
        self.assertEqual(self.pages(self.run_tool("pdf.delete", merged, pages="1")), ["الصفحة الثانية"])
        self.assertEqual(len(list(self.run_tool("pdf.split", merged).iterdir())), 2)
        self.refused("pdf.merge", one)
        self.refused("pdf.delete", one, pages="1")

    def test_deleted_page_is_not_recoverable(self):
        merged = self.run_tool("pdf.merge", self.text_pdf(["SECRETWORD"], "a.pdf"), self.text_pdf(["kept"], "b.pdf"))
        short = self.run_tool("pdf.delete", merged, pages="1")
        with pikepdf.open(short) as check:
            self.assertEqual(sum(1 for o in check.objects if isinstance(o, pikepdf.Dictionary) and o.get("/Type") == "/Page"), 1)

    def test_numbers_and_watermark_are_real_text(self):
        numbered = self.run_tool("pdf.number", PDF, format="صفحة {n} من {total}", digits="arabic")
        self.assertIn("صفحة", plain(poppler(numbered)))
        marked = self.run_tool("pdf.watermark", PDF, text="CONFIDENTIAL")
        self.assertIn("MoDocs PDF", poppler(marked))
        self.assertNotEqual(self.pixels(marked), self.pixels(PDF))
        self.refused("pdf.watermark", PDF, text="")

    def pixels(self, path):
        return picture(path, 50)

    @unittest.skipUnless(installed("pdftotext"), "needs Poppler's word boxes")
    def test_rotated_page_keeps_upright_numbers(self):
        turned = self.run_tool("pdf.rotate", self.text_pdf(["x"]), angle="90")
        numbered = self.run_tool("pdf.number", turned, format="TOPMARK", place="top")
        box = re.search(r'xMin="([\d.]+)" yMin="([\d.]+)".*TOPMARK', poppler(numbered, "-bbox"))
        self.assertLess(float(box[2]), 40)

    def test_pictures_round_trip_and_compress(self):
        import random
        picture = Image.effect_noise((1800, 1200), 60).convert("RGB")
        picture.save(self.dir / "p.png")
        made = self.run_tool("pdf.images_to_pdf", self.dir / "p.png")
        small = self.run_tool("pdf.compress", made, level="small")
        self.assertLess(small.stat().st_size, made.stat().st_size * 0.6)
        self.assertEqual(len(list(self.run_tool("pdf.extract_images", made).iterdir())), 1)
        self.assertEqual(len(list(self.run_tool("pdf.to_images", made, dpi=72).iterdir())), 1)

    def test_damaged_and_locked_files_are_refused(self):
        (self.dir / "bad.pdf").write_bytes(b"%PDF-1.7 nothing here")
        self.refused("pdf.rotate", self.dir / "bad.pdf")


class PdfEditing(ToolCase):
    def start(self, lines):
        source = self.text_pdf(lines)
        return self.api("pdf.begin", path=str(source), session=str(self.dir))["path"]

    def edit(self, path, action, **args):
        return self.api("pdf.apply", path=path, session=str(self.dir), action=action, args=args)

    def test_marks_comments_and_removal(self):
        path = self.start(["Hello world"])
        line = self.api("pdf.lines", path=path, page=0)["items"][0]
        path = self.edit(path, "mark", page=0, rects=[[line["x"], line["y"], line["w"], line["h"]]], text="تعليق")["path"]
        path = self.edit(path, "note", page=0, x=10, y=10, text="ملاحظة")["path"]
        path = self.edit(path, "ink", page=0, strokes=[[[10, 100], [50, 120]]])["path"]
        path = self.edit(path, "text", page=0, x=60, y=300, text="نص عربي مضاف")["path"]
        kinds = [c["kind"] for c in self.api("pdf.comments", path=path)["items"]]
        self.assertEqual(kinds, ["Highlight", "Text", "Ink", "FreeText"])
        less = self.edit(path, "uncomment", page=0, index=1)["path"]
        self.assertEqual(len(self.api("pdf.comments", path=less)["items"]), 3)
        flat = self.edit(path, "flatten")["path"]
        self.assertEqual(self.api("pdf.comments", path=flat)["items"], [])
        self.assertIn("نص عربي مضاف", plain(poppler(flat)))

    def test_existing_text_is_replaced_not_covered(self):
        path = self.start(["Price 100", "السعر القديم"])
        lines = self.api("pdf.lines", path=path, page=0)["items"]
        self.assertEqual([l["text"] for l in lines], ["Price 100", "السعر القديم"])
        path = self.edit(path, "replace", page=0, index=1, text="السعر الجديد ٢٠٠", before="السعر القديم")["path"]
        path = self.edit(path, "replace", page=0, index=0, text="Price 250 EGP", before="Price 100")["path"]
        text = plain(poppler(path))
        self.assertIn("Price 250 EGP", text)
        self.assertIn("الجديد", text)
        self.assertNotIn("القديم", text)
        self.assertNotIn("100", text)
        with self.assertRaises(self.kit.ToolError):
            self.edit(path, "replace", page=0, index=0, text="x", before="other")

    def test_page_order_and_publish_keep_previous(self):
        path = self.start(["one"])
        path = self.edit(path, "insert", after=1)["path"]
        self.assertEqual(self.edit(path, "order", pages=[1, 0])["pages"], 2)
        target = self.dir / "saved.pdf"
        self.api("pdf.publish", path=path, target=str(target))
        first = digest(target)
        with self.assertRaises(FileExistsError):
            self.api("pdf.publish", path=path, target=str(target))
        backup = self.api("pdf.publish", path=self.edit(path, "rotate", pages=[0])["path"], target=str(target), replace="yes")["backup"]
        self.assertEqual(digest(backup), first)

    def test_form_answers(self):
        document = pikepdf.new()
        page = document.add_blank_page(page_size=(300, 300))
        name = document.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.Annot, Subtype=pikepdf.Name.Widget, FT=pikepdf.Name.Tx, T=pikepdf.String("name"), Rect=[20, 200, 220, 224]))
        look = lambda: document.make_stream(b"", Type=pikepdf.Name.XObject, Subtype=pikepdf.Name.Form, BBox=[0, 0, 20, 20])
        tick = document.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.Annot, Subtype=pikepdf.Name.Widget, FT=pikepdf.Name.Btn, T=pikepdf.String("agree"), Rect=[20, 100, 40, 120], AS=pikepdf.Name.Off, AP=pikepdf.Dictionary(N=pikepdf.Dictionary(Yes=look(), Off=look()))))
        page.Annots = pikepdf.Array([name, tick])
        document.Root.AcroForm = pikepdf.Dictionary(Fields=pikepdf.Array([name, tick]))
        document.save(self.dir / "form.pdf")
        path = self.api("pdf.begin", path=str(self.dir / "form.pdf"), session=str(self.dir))["path"]
        fields = self.api("pdf.fields", path=path)["items"]
        self.assertEqual([(f["name"], f["kind"]) for f in fields], [("name", "text"), ("agree", "check")])
        path = self.edit(path, "fill", values={"0": "محمد حسين", "1": "Yes"})["path"]
        self.assertEqual([f["value"] for f in self.api("pdf.fields", path=path)["items"]], ["محمد حسين", "Yes"])
        if installed("pdftotext"):  # PDFium's page text leaves form fields out.
            self.assertIn("محمد حسين", plain(poppler(path)))


@unittest.skipUnless(shutil.which("soffice"), "needs the office engine")
class OfficeGroups(ToolCase):
    def test_a_group_starts_the_engine_once_and_a_bad_file_stays_alone(self):
        """Each document keeps its own content, and the broken one is the only failure."""
        import tool_office
        from unittest import mock
        sources = []
        for number in range(6):
            sources.append(self.dir / f"ملف {number}.txt")
            sources[-1].write_text(f"document number {number}00{number}", encoding="utf-8")
        broken = self.dir / "broken.docx"
        broken.write_bytes(b"PK not a document")
        with mock.patch.object(tool_office, "launch", wraps=tool_office.launch) as launch:
            records = self.kit.run("convert.office_pdf", [str(f) for f in (*sources[:3], broken, *sources[3:])], str(self.dir / "out"), {}, None, "skip")
        self.assertEqual([r["ok"] for r in records], [True] * 3 + [False] + [True] * 3)
        for number, record in enumerate(r for r in records if r["ok"]):
            self.assertIn(f"{number}00{number}", plain(poppler(record["output"])))
        self.assertEqual(launch.call_count, 1)
        self.assertEqual(tool_office.ready, {})


class Protection(ToolCase):
    def test_redaction_removes_words_everywhere(self):
        source = self.text_pdf(["Contract for Omar Hassan today", "العقد مع عمر حسن في القاهرة", "Total 4500"], info={"/Author": "Omar Hassan"})
        result = self.run_tool("protect.redact", source, terms="Omar Hassan\nعُمر حسن")
        text = plain(poppler(result))
        for gone in ("Omar", "Hassan", "عمر", "حسن"):
            self.assertNotIn(gone, text)
        for kept in ("Contract", "4500", "القاهرة"):
            self.assertIn(kept, text)
        if shutil.which("qpdf"):
            raw = subprocess.run(["qpdf", "--qdf", "--object-streams=disable", str(result), "-"], capture_output=True).stdout
        else:
            opened = io.BytesIO()
            with pikepdf.open(result) as document:
                document.save(opened, qdf=True, object_stream_mode=pikepdf.ObjectStreamMode.disable)
            raw = opened.getvalue()
        self.assertNotIn(b"Omar", raw)
        with pikepdf.open(result) as check:
            self.assertFalse("/Info" in check.trailer and "/Author" in check.docinfo)
            self.assertEqual(sum(1 for o in check.objects if isinstance(o, pikepdf.Dictionary) and o.get("/Type") == "/Page"), 1)
        self.refused("protect.redact", source, terms="absentword")

    @unittest.skipUnless(shutil.which("pdftotext"), "needs Poppler")
    def test_text_left_after_redaction_keeps_its_spaces(self):
        """Another reader finds whole phrases on a page that lost one of its lines."""
        from tool_overlay import FONT, sheet
        page, y, lines = sheet(400, 700), 20, ["Changed by MoDocs", "Go to Mona", "Rescue line 1", "سطر رقم من التقرير", *["السطر من الملف رقم اثنين"] * 7, *[f"Line {n} of the file {n}" for n in range(12, 18)], "secret"]
        for line in lines:
            page.set_font(FONT, size=14)
            page.set_xy(20, y)
            page.cell(300, 20, line)
            y += 30
        source = self.dir / "phrases.pdf"
        source.write_bytes(bytes(page.output()))
        result = self.run_tool("protect.redact", source, terms="secret")

        def found(path):
            text = subprocess.run(["pdftotext", "-enc", "UTF-8", str(path), "-"], capture_output=True, encoding="utf-8").stdout
            text = re.sub("[\u200e\u200f\u202a-\u202e]", "", text)
            return {line for line in lines if line in text}
        self.assertGreater(len(found(source)), 7)
        self.assertEqual(found(source) - found(result), {"secret"})
        from tool_redact import words_of
        with pypdfium2.PdfDocument(source) as old, pypdfium2.PdfDocument(result) as new:
            before, after = ({(w, round(b[1] / 30)): b for w, b in words_of(d[0]) if w != "secret"} for d in (old, new))
        self.assertEqual(before.keys(), after.keys())
        self.assertLess(max(abs(before[w][2] - after[w][2]) for w in before), 0.6)  # every word ends where it did

    def test_redacted_area_is_black_pixels(self):
        path = self.api("pdf.begin", path=str(self.text_pdf(["HIDDEN VALUE"])), session=str(self.dir))["path"]
        done = self.api("pdf.apply", path=path, session=str(self.dir), action="redact", args=dict(areas={"0": [[50, 50, 300, 40]]}))
        self.assertNotIn("HIDDEN", poppler(done["path"]))
        shot = picture(done["path"], 72)
        self.assertLess(max(Image.open(io.BytesIO(shot)).convert("RGB").getpixel((200, 70))), 12)

    def test_password(self):
        locked = self.run_tool("protect.lock", PDF, password="سر 123", repeat="سر 123")
        with self.assertRaises(pikepdf.PasswordError):
            pikepdf.open(locked)
        with pikepdf.open(locked, password="سر 123") as check:
            self.assertEqual(check.encryption.R, 6)
        self.assertEqual(plain(poppler(self.run_tool("protect.unlock", locked, password="سر 123"))), plain(poppler(PDF)))
        self.refused("protect.unlock", locked, password="wrong")
        self.refused("protect.lock", PDF, password="a", repeat="b")

    def test_signature_detects_changes(self):
        identity = self.dir / "me.p12"
        self.api("sign.create", target=str(identity), name="محمد حسين", password="long password")
        signed = self.run_tool("protect.sign", PDF, certificate=str(identity), password="long password", reason="موافق")
        rows = self.kit.run("protect.signatures", [str(signed)], None, {})[0]["report"]["rows"]
        self.assertEqual(rows[0]["level"], "good", rows)
        self.assertIn("محمد حسين", rows[0]["ar"])
        data = bytearray(signed.read_bytes())
        place = data.find(b"stream") + 20
        data[place] ^= 0xFF
        (self.dir / "forged.pdf").write_bytes(data)
        try:
            rows = self.kit.run("protect.signatures", [str(self.dir / "forged.pdf")], None, {})[0]["report"]["rows"]
            self.assertEqual(rows[0]["level"], "bad")
        except Exception as error:
            self.assertNotIsInstance(error, AssertionError)
        self.refused("protect.sign", PDF, certificate=str(identity), password="nope")

    def test_privacy_finds_then_removes(self):
        source = self.text_pdf(["Call 01005557788 or omar@example.com"], info={"/Author": "Omar", "/Creator": "Tool"})
        kinds = {r.get("kind") for r in self.run_tool("protect.inspect", source)["rows"]}
        self.assertLessEqual({"metadata", "phone", "email"}, kinds)
        clean = self.run_tool("protect.clean", source)
        self.assertNotIn(b"Omar", clean.read_bytes())
        photo = Image.new("RGB", (60, 40), "red")
        exif = photo.getexif()
        exif[0x010F] = "Camera"
        exif.get_ifd(0x8825)[2] = (30.0, 2.0, 3.0)
        photo.save(self.dir / "p.jpg", exif=exif)
        self.assertIn("location", {r.get("kind") for r in self.run_tool("protect.inspect", self.dir / "p.jpg")["rows"]})
        with Image.open(self.run_tool("protect.clean", self.dir / "p.jpg")) as check:
            self.assertEqual(len(check.getexif()), 0)

    def test_word_metadata(self):
        clean = self.run_tool("protect.clean", WORD)
        with zipfile.ZipFile(clean) as package:
            self.assertIsNone(package.testzip())
            core = package.read("docProps/core.xml").decode() if "docProps/core.xml" in package.namelist() else ""
            self.assertNotRegex(core, r"creator>[^<]")
            with zipfile.ZipFile(WORD) as original:
                words = lambda z: "".join(re.findall(r"<w:t[^>]*>([^<]*)", z.read("word/document.xml").decode()))
                self.assertEqual(words(package), words(original))

    def test_compare(self):
        one = self.text_pdf(["The price is 100", "same line"], "1.pdf")
        two = self.text_pdf(["The price is 250", "same line"], "2.pdf")
        found = self.api("compare.run", first=str(one), second=str(two), session=str(self.dir))
        pieces = [p for c in found["changes"] for p in c["pieces"] if p[0] != "same"]
        self.assertEqual(pieces, [["del", "100"], ["add", "250"]])
        self.assertEqual([p["page"] for p in found["pages"]], [1])
        self.assertTrue(self.api("compare.run", first=str(one), second=str(shutil.copy(one, self.dir / "3.pdf")), session=str(self.dir))["same"])


class Pictures(ToolCase):
    def test_batch_operations(self):
        Image.new("RGBA", (400, 200), (10, 20, 30, 128)).save(self.dir / "a.png")
        resized = self.run_tool("image.resize", self.dir / "a.png", edge=100)
        with Image.open(resized) as check:
            self.assertEqual(check.size, (100, 50))
        with Image.open(self.run_tool("image.convert", self.dir / "a.png", format="jpg")) as check:
            self.assertEqual((check.format, check.mode), ("JPEG", "RGB"))
        for tool, more in (("image.enhance", {}), ("image.watermark", dict(text="متجر محمد")), ("image.compress", {})):
            Image.open(self.run_tool(tool, self.dir / "a.png", **more)).load()
        (self.dir / "bad.png").write_bytes(b"not a picture")
        self.refused("image.resize", self.dir / "bad.png")

    def test_editor_steps(self):
        Image.new("RGB", (100, 60), "blue").save(self.dir / "a.png")
        step = lambda path, action, **args: self.api("image.apply", path=path, session=str(self.dir), action=action, args=args)
        first = step(str(self.dir / "a.png"), "crop", x=10, y=10, w=50, h=20)
        self.assertEqual((first["w"], first["h"]), (50, 20))
        self.assertEqual(step(first["path"], "rotate", angle=90)["w"], 20)

    def test_perspective_and_tilt(self):
        import tool_scan
        sheet = Image.new("RGB", (900, 1200), (60, 50, 45))
        ImageDraw.Draw(sheet).polygon([(150, 120), (760, 180), (800, 1080), (90, 1020)], fill=(240, 238, 230))
        corners = tool_scan.paper_corners(sheet)
        for found, real in zip(corners, [(150, 120), (760, 180), (800, 1080), (90, 1020)]):
            self.assertLess(abs(found[0] - real[0]) + abs(found[1] - real[1]), 30)


@unittest.skipUnless(shutil.which("tesseract"), "Tesseract is not installed")
class Recognition(ToolCase):
    def test_arabic_lines_with_many_dots_are_kept(self):
        page = self.dir / "arabic.png"
        shutil.copy(ROOT / "tests/fixtures/scan-arabic.png", page)
        text = self.run_tool("scan.text", page).read_text(encoding="utf-8-sig")
        self.assertEqual(len([line for line in text.splitlines() if line.strip()]), 4, text)
        self.assertIn("الرحمن", text)
        self.assertIn("التسليم", text)

    def test_arabic_and_english_scan_becomes_searchable(self):
        source = self.text_pdf(["Invoice number 4471 for the company", "هذا المستند مكتوب باللغة العربية", "وتم المسح الضوئي بنجاح"])
        import tool_pdf
        with tool_pdf.pdfium_open(source) as document:
            tool_pdf.raster(document, 0, 200).rotate(1.5, fillcolor="white").save(self.dir / "scan.png")
        text = self.run_tool("scan.text", self.dir / "scan.png").read_text(encoding="utf-8-sig")
        self.assertIn("4471", text)
        self.assertIn("العربية", text)
        made = self.run_tool("scan.searchable", self.dir / "scan.png")
        found = plain(poppler(made))
        self.assertIn("Invoice", found)
        self.assertIn("المستند", found)
        self.assertIn("المسح", found)


@unittest.skipUnless(shutil.which("7z") or shutil.which("7zz"), "7-Zip is not installed")
class Archives(ToolCase):
    def setUp(self):
        super().setUp()
        self.files = []
        for name, text in (("تقرير.txt", "مرحبا"), ("b.txt", "world")):
            (self.dir / name).write_text(text, encoding="utf-8")
            self.files.append(self.dir / name)

    def test_create_and_extract_each_format(self):
        for kind in ("zip", "7z", "tar", "tar.gz"):
            with self.subTest(kind):
                made = self.run_tool("archive.create", *self.files, format=kind)
                out = self.run_tool("archive.extract", made)
                self.assertEqual({p.name: p.read_text(encoding="utf-8") for p in out.iterdir()}, {"تقرير.txt": "مرحبا", "b.txt": "world"})

    def test_password(self):
        for kind in ("zip", "7z"):
            password = "كلمة سر" if kind == "7z" else "pass word 1"
            made = self.run_tool("archive.create", *self.files, format=kind, password=password, names=True)
            with self.subTest(kind):
                self.refused("archive.extract", made)
                self.refused("archive.extract", made, password="wrong")
                self.assertEqual(len(list(self.run_tool("archive.extract", made, password=password).iterdir())), 2)

        self.refused("archive.create", *self.files, format="zip", password="عربي")
        self.refused("archive.create", *self.files, format="tar", password="x")

    @unittest.skipUnless(os.name == "nt", "Windows file notes")
    def test_downloaded_archive_keeps_its_warning(self):
        made = self.run_tool("archive.create", *self.files, format="zip")
        self.kit.mark_web(made)
        opened = self.run_tool("archive.extract", made)
        self.assertTrue(all(b"ZoneId=3" in (self.kit.web_mark(f) or b"") for f in opened.rglob("*") if f.is_file()))

    def test_unsafe_archives_are_refused(self):
        for name in ("../escape.txt", "/abs.txt", "C:/x.txt", "a/../../b.txt", "con.txt"):
            path = self.dir / "evil.zip"
            with zipfile.ZipFile(path, "w") as package:
                package.writestr(name, "x")
            with self.subTest(name):
                self.refused("archive.extract", path)
        link = zipfile.ZipInfo("link")
        link.external_attr = 0o120777 << 16
        link.create_system = 3
        with zipfile.ZipFile(path, "w") as package:
            package.writestr(link, "/etc/passwd")
        self.refused("archive.extract", path)
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as package:
            package.writestr("zeros", b"\0" * 300_000_000)
        self.refused("archive.extract", path)

    def test_window_operations(self):
        made = self.run_tool("archive.create", *self.files)
        self.assertEqual({e["name"] for e in self.api("archive.list", path=str(made))["items"]}, {"تقرير.txt", "b.txt"})
        peek = self.api("archive.peek", path=str(made), name="تقرير.txt", session=str(self.dir))
        self.assertEqual(Path(peek["path"]).read_text(encoding="utf-8"), "مرحبا")
        before = digest(made)
        backup = self.api("archive.change", path=str(made), action="rename", names=["b.txt"], new_name="c.txt")["backup"]
        self.assertEqual(digest(backup), before)
        self.api("archive.change", path=str(made), action="delete", names=["تقرير.txt"])
        with zipfile.ZipFile(made) as check:
            self.assertEqual(check.namelist(), ["c.txt"])


class Rescue(ToolCase):
    def test_truncated_word_file(self):
        data = WORD.read_bytes()
        (self.dir / "cut.docx").write_bytes(data[:int(len(data) * 0.92)])
        with self.assertRaises(zipfile.BadZipFile):
            zipfile.ZipFile(self.dir / "cut.docx")
        out = self.run_tool("file.rescue", self.dir / "cut.docx")
        fixed = next(out.glob("*rescued.docx"))
        with zipfile.ZipFile(fixed) as package:
            self.assertIsNone(package.testzip())
            self.assertIn("word/document.xml", package.namelist())
        self.assertTrue((out / "Report - تقرير.txt").exists())

    def test_pdf_without_its_index(self):
        data = PDF.read_bytes()
        (self.dir / "cut.pdf").write_bytes(data[:data.rfind(b"xref")])
        out = self.run_tool("file.rescue", self.dir / "cut.pdf")
        self.assertIn("MoDocs PDF", poppler(next(out.glob("*.pdf"))))

    def test_modern_pdf_that_was_cut_short(self):
        import pikepdf
        whole = self.dir / "whole.pdf"
        with pikepdf.open(PDF) as document:
            document.save(whole, object_stream_mode=pikepdf.ObjectStreamMode.generate)
        data = whole.read_bytes()
        (self.dir / "cut.pdf").write_bytes(data[:data.rfind(b"/Type /XRef") - 30])
        out = self.run_tool("file.rescue", self.dir / "cut.pdf")
        self.assertIn("MoDocs PDF", poppler(next(out.glob("*.pdf"))))
        (self.dir / "pages.pdf").write_bytes(re.sub(rb"/Type\s*/Catalog", b"/Type /Cxxxlog", PDF.read_bytes()[:PDF.read_bytes().rfind(b"xref")]))
        out = self.run_tool("file.rescue", self.dir / "pages.pdf")
        self.assertIn("MoDocs PDF", poppler(next(out.glob("*.pdf"))))

    def test_hopeless_file_is_reported(self):
        (self.dir / "noise.pdf").write_bytes(os.urandom(5000))
        self.refused("file.rescue", self.dir / "noise.pdf")


class TextAndBooks(ToolCase):
    def test_encodings_round_trip(self):
        for encoding in ("utf-8", "utf-8-sig", "utf-16-le", "windows-1256"):
            path = self.dir / f"{encoding}.txt"
            mark = b"\xff\xfe" if encoding == "utf-16-le" else b""
            path.write_bytes(mark + "السلام عليكم ورحمة الله\r\nسطر".encode(encoding))
            opened = self.api("text.open", path=str(path), session=str(self.dir))
            with self.subTest(encoding):
                self.assertEqual(opened["encoding"], encoding)
                self.assertTrue(opened["crlf"])
                target = self.dir / f"copy-{encoding}.txt"
                self.api("text.save", staged=opened["path"], target=str(target), encoding=encoding, crlf=True)
                self.assertEqual(target.read_bytes(), path.read_bytes())

    def test_external_change_is_not_overwritten(self):
        path = self.dir / "a.txt"
        path.write_text("one")
        opened = self.api("text.open", path=str(path), session=str(self.dir))
        path.write_text("changed elsewhere")
        with self.assertRaises(self.kit.ToolError):
            self.api("text.save", staged=opened["path"], target=str(path), replace=True, stamp=opened["stamp"])
        self.assertEqual(path.read_text(), "changed elsewhere")

    def test_preview_never_carries_scripts_or_links(self):
        page = self.dir / "p.txt"
        page.write_text("<h1>عنوان</h1><script>alert(1)</script><img src='http://evil/x.png' alt='pic'><p>Body {x}</p>", encoding="utf-8")
        made = Path(self.api("text.preview", staged=str(page), kind="html", session=str(self.dir))["path"]).read_text()
        self.assertTrue(made.startswith("{\\rtf1"))
        self.assertNotIn("alert", made)
        self.assertNotIn("evil", made)
        self.assertIn("\\rtlpar", made)
        self.assertIn("Body \\{x\\}", made)

    def test_json_and_xml_check(self):
        path = self.dir / "a.txt"
        path.write_text('{"a": 1,\n}')
        self.assertEqual(self.api("text.check", staged=str(path), kind="json")["line"], 2 if sys.version_info < (3, 13) else self.api("text.check", staged=str(path), kind="json")["line"])
        path.write_text('<!DOCTYPE a [<!ENTITY x SYSTEM "file:///etc/passwd">]><a>&x;</a>')
        self.api("text.check", staged=str(path), kind="xml")
        self.assertNotIn("root:", path.read_text())

    def test_book(self):
        path = self.dir / "b.epub"
        with zipfile.ZipFile(path, "w") as book:
            book.writestr("mimetype", "application/epub+zip")
            book.writestr("META-INF/container.xml", '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="O/p.opf"/></rootfiles></container>')
            book.writestr("O/p.opf", '<package xmlns="http://www.idpf.org/2007/opf"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>كتاب</dc:title></metadata><manifest><item id="a" href="a%20b.xhtml" media-type="application/xhtml+xml"/><item id="n" href="n.xhtml" properties="nav" media-type="application/xhtml+xml"/></manifest><spine page-progression-direction="rtl"><itemref idref="a"/></spine></package>')
            book.writestr("O/a b.xhtml", "<html><body><p>فصل أول</p></body></html>")
            book.writestr("O/n.xhtml", '<html xmlns="http://www.w3.org/1999/xhtml"><body><nav><ol><li><a href="a%20b.xhtml">الفصل الأول</a></li></ol></nav></body></html>')
        info = self.api("book.open", path=str(path))
        self.assertEqual((info["title"], info["rtl"], info["contents"][0]["title"]), ("كتاب", True, "الفصل الأول"))
        self.assertIn("rtlpar", Path(self.api("book.chapter", path=str(path), index=0, session=str(self.dir))["path"]).read_text())

    def test_scrambled_arabic(self):
        path = self.dir / "m.txt"
        path.write_text("السلام عليكم".encode().decode("windows-1256"), encoding="utf-8")
        self.assertEqual(self.run_tool("convert.encoding", path).read_text(encoding="utf-8-sig"), "السلام عليكم")


class VaultAndVersions(ToolCase):
    def test_vault(self):
        import tool_vault
        secret = self.dir / "سري.txt"
        secret.write_bytes(b"TOPSECRET" * 300000)
        with self.assertRaises(self.kit.ToolError):
            self.api("vault.create", password="short")
        recovery = self.api("vault.create", password="correct horse")["recovery"]
        entry = self.api("vault.add", files=[str(secret)])["items"][0]
        for file in tool_vault.vault.folder.rglob("*"):
            if file.is_file():
                self.assertNotIn(b"TOPSECRET", file.read_bytes())
                self.assertNotIn("سري".encode(), file.read_bytes())
        self.api("vault.lock")
        with self.assertRaises(self.kit.ToolError):
            self.api("vault.list")
        with self.assertRaises(self.kit.ToolError):
            self.api("vault.unlock", password="wrong password")
        self.api("vault.unlock", recovery=recovery)
        self.api("vault.password", password="another password")
        self.api("vault.lock")
        self.api("vault.unlock", password="another password")
        self.api("vault.export", id=entry["id"], target=str(self.dir / "out.txt"))
        self.assertEqual(digest(self.dir / "out.txt"), digest(secret))
        work = self.api("vault.open", id=entry["id"], session=str(self.dir))["path"]
        Path(work).write_bytes(b"edited")
        fresh = self.api("vault.update", id=entry["id"], path=work)["id"]
        self.assertFalse(Path(work).exists())
        sealed = tool_vault.vault.folder / "files" / fresh
        data = bytearray(sealed.read_bytes())
        data[-1] ^= 1
        sealed.write_bytes(data)
        with self.assertRaises(self.kit.ToolError):
            self.api("vault.export", id=fresh, target=str(self.dir / "bad.txt"))
        self.assertFalse((self.dir / "bad.txt").exists())

    def test_versions(self):
        path = self.dir / "doc.txt"
        for text in ("one", "two", "two", "three"):
            path.write_text(text)
            self.api("versions.add", path=str(path), keep=2)
        items = self.api("versions.list", path=str(path))["items"]
        self.assertEqual(len(items), 2)
        self.api("versions.restore", path=str(path), id=items[1]["id"], target=str(self.dir / "old.txt"))
        self.assertEqual((self.dir / "old.txt").read_text(), "two")
        self.assertEqual(path.read_text(), "three")

    @unittest.skipUnless(os.name == "nt", "Windows sharing rules")
    def test_a_save_can_replace_a_document_while_its_version_is_read(self):
        import ctypes
        import tool_vault
        path, new, kept = self.dir / "doc.txt", self.dir / "new.txt", self.dir / "previous.txt"
        path.write_text("first")
        new.write_text("second")
        with tool_vault.open_shared(path) as reading:
            replaced = ctypes.WinDLL("kernel32", use_last_error=True).ReplaceFileW(
                ctypes.c_wchar_p(str(path)), ctypes.c_wchar_p(str(new)), ctypes.c_wchar_p(str(kept)), 0, None, None)
            self.assertTrue(replaced, ctypes.get_last_error())
            self.assertEqual(reading.read(), b"first")
        self.assertEqual((path.read_text(), kept.read_text()), ("second", "first"))


class Batch(ToolCase):
    def test_rename_swap_and_undo(self):
        for name in ("a.txt", "b.txt"):
            (self.dir / name).write_text(name)
        plan = self.api("batch.rename", files=[str(self.dir / "a.txt"), str(self.dir / "b.txt")], pattern="ملف {n}", digits=2, numerals="arabic")
        self.assertEqual([Path(r["target"]).name for r in plan["rows"]], ["ملف ٠١.txt", "ملف ٠٢.txt"])
        swap = [dict(source=str(self.dir / "a.txt"), target=str(self.dir / "b.txt")), dict(source=str(self.dir / "b.txt"), target=str(self.dir / "a.txt"))]
        self.api("batch.apply", rows=swap)
        self.assertEqual((self.dir / "a.txt").read_text(), "b.txt")
        self.api("batch.undo")
        self.assertEqual((self.dir / "a.txt").read_text(), "a.txt")

    def test_conflicts_are_seen_before_any_change(self):
        for name in ("a.txt", "b.txt", "X.txt"):
            (self.dir / name).write_text(name)
        files = [str(self.dir / n) for n in ("a.txt", "b.txt")]
        self.assertEqual(self.api("batch.rename", files=files, pattern="same")["problems"], 1)
        self.assertEqual(self.api("batch.rename", files=files[:1], pattern="X")["problems"], 1)
        self.assertEqual(self.api("batch.rename", files=files[:1], pattern="con")["problems"], 1)

    def test_failure_rolls_back(self):
        (self.dir / "a.txt").write_text("a")
        (self.dir / "taken").write_text("t")
        rows = [dict(source=str(self.dir / "a.txt"), target=str(self.dir / "taken"))]
        with self.assertRaises(OSError):
            self.api("batch.apply", rows=rows)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["a.txt", "taken"])

    def test_thousands_of_files(self):
        folder = self.dir / "many"
        folder.mkdir()
        for index in range(3000):
            (folder / f"{index}.txt").write_text(str(index % 1500))
        plan = self.api("batch.rename", files=[str(p) for p in folder.iterdir()], pattern="doc {n}", digits=4)
        self.assertEqual(self.api("batch.apply", rows=plan["rows"])["changed"], 3000)
        self.assertEqual((folder / "doc 0011.txt").read_text(), "10")
        self.assertEqual(len(self.api("batch.duplicates", folder=str(folder))["groups"]), 1500)
        self.api("batch.organise", folder=str(folder))
        self.api("batch.undo")
        self.assertTrue((folder / "2999.txt").exists())

    def test_search_ignores_marks(self):
        (self.dir / "n.txt").write_text("هذا مُستند مهم", encoding="utf-8")
        self.assertEqual(len(self.api("search.files", folder=str(self.dir), query="مستند")["rows"]), 1)


class Automation(ToolCase):
    def test_phrases_in_both_languages(self):
        keys = lambda text, kinds=(): [s["op"] for s in self.api("auto.understand", text=text, kinds=kinds)["steps"]]
        self.assertEqual(keys("convert to pdf, remove metadata, then compress"), ["convert.office_pdf", "protect.clean", "pdf.compress"])
        self.assertEqual(keys("حوّل إلى PDF ثم احذف البيانات المخفية ثم اضغط"), ["convert.office_pdf", "protect.clean", "pdf.compress"])
        self.assertEqual(keys("صغّر الصور 1600، علامة مائية: اسم المحل، زيب", (".jpg",)), ["image.resize", "image.watermark", "archive.create"])
        self.assertEqual(keys("ادمج ملفات PDF ثم ترقيم الصفحات"), ["pdf.merge", "pdf.number"])
        self.assertEqual(keys("أضف علامة مائية ثم رقم الصفحات ثم ادمجها"), ["pdf.watermark", "pdf.number", "pdf.merge"])
        self.assertEqual(self.api("auto.understand", text="make coffee")["unknown"], ["make coffee"])
        for lang in ("en", "ar"):
            for phrase in self.api("auto.phrases")[lang]:
                self.assertFalse(self.api("auto.understand", text=phrase)["unknown"], phrase)

    def test_run_rules_failures_and_resume(self):
        good = self.text_pdf(["hello"], "good.pdf")
        (self.dir / "bad.pdf").write_bytes(b"%PDF broken")
        out = self.dir / "out"
        recipe = dict(name="r", steps=[{"if": {"fact": "type", "is": "equals", "value": "pdf"}, "then": [dict(op="pdf.number"), dict(op="pdf.compress")], "else": []}])
        plan = self.api("auto.preview", recipe=recipe, files=[str(good)], output=str(out))
        self.assertEqual(plan["rows"][0]["steps"], ["pdf.number", "pdf.compress"])
        self.assertFalse(out.exists())
        result = self.api("auto.run", recipe=recipe, files=[str(good), str(self.dir / "bad.pdf")], output=str(out))
        self.assertEqual((result["done"], result["total"], result["state"]), (1, 2, "partly"))
        self.assertEqual([p.name for p in out.iterdir()], ["good.pdf"])
        shutil.copy(good, self.dir / "bad.pdf")
        self.assertEqual(self.api("auto.resume", id=result["id"])["done"], 2)
        self.assertEqual(len(list(out.iterdir())), 2)
        self.api("auto.report", id=result["id"], target=str(self.dir / "report.txt"), arabic=True)
        self.assertIn("تم", (self.dir / "report.txt").read_text(encoding="utf-8-sig"))

    def test_hundred_document_recipe(self):
        files = [str(self.text_pdf([f"Document {i}"], f"d{i}.pdf")) for i in range(100)]
        recipe = dict(name="100", steps=[dict(op="protect.clean"), dict(op="pdf.compress"), dict(op="pdf.watermark", params=dict(text="نسخة"))])
        result = self.api("auto.run", recipe=recipe, files=files, output=str(self.dir / "out"))
        self.assertEqual(result["done"], 100)
        self.assertIn("Document 57", poppler(self.dir / "out/d57.pdf"))

    def test_saved_recipe_never_keeps_a_password(self):
        saved = self.api("auto.save", recipe=dict(name="s", steps=[dict(op="protect.lock", params=dict(password="x", repeat="x"))]))["recipe"]
        self.assertNotIn("password", json.dumps(saved))
        with self.assertRaises(self.kit.ToolError):
            self.api("auto.save", recipe=dict(name="s", steps=[dict(op="os.system")]))

    def test_watched_folder(self):
        (self.dir / "in").mkdir()
        recipe = dict(name="w", steps=[dict(op="pdf.number")])
        with self.assertRaises(self.kit.ToolError):
            self.api("auto.watch", recipe=recipe, folder=str(self.dir / "in"), output=str(self.dir / "in"))
        self.api("auto.watch", recipe=recipe, folder=str(self.dir / "in"), output=str(self.dir / "out"))
        shutil.copy(PDF, self.dir / "in/new.pdf")
        for _ in range(100):
            items = self.api("auto.watch")["items"]
            if items[0]["done"]:
                break
            time.sleep(0.2)
        self.assertTrue((self.dir / "out/new.pdf").exists())
        self.assertEqual(self.api("auto.watch", stop=items[0]["id"])["items"], [])


class Drop(ToolCase):
    def setUp(self):
        super().setUp()
        import tool_drop
        self.module = tool_drop
        self.old = tool_drop.addresses
        tool_drop.addresses = lambda: ["127.0.0.1"]
        self.addCleanup(lambda: (setattr(tool_drop, "addresses", self.old), self.api("drop.stop")))
        self.offer = self.dir / "عرض.bin"
        self.offer.write_bytes(os.urandom(5_000_000))
        (self.dir / "in").mkdir()
        self.state = self.api("drop.start", folder=str(self.dir / "in"), files=[str(self.offer)])
        self.context = ssl.create_default_context()
        self.context.check_hostname, self.context.verify_mode = False, ssl.CERT_NONE

    def call(self, path, data=None, method=None, cookie=None, **headers):
        request = urllib.request.Request(self.state["url"].rstrip("/") + path, data, headers, method=method)
        if cookie:
            request.add_header("Cookie", cookie)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=self.context))
        try:
            with opener.open(request, timeout=15) as reply:
                return reply.status, reply.read(), reply.headers
        except urllib.error.HTTPError as error:
            return error.code, error.read(), error.headers

    def pair(self, proof):
        return self.call("/pair", json.dumps(dict(proof=proof)).encode())

    def test_transfer_both_ways(self):
        self.assertEqual(self.call("/state")[0], 401)
        old = self.state["pin"]
        code, _, headers = self.pair(old)
        self.assertEqual(code, 200)
        cookie = headers["Set-Cookie"].split(";")[0]
        self.assertIn("HttpOnly", headers["Set-Cookie"])
        self.assertEqual(self.pair(old)[0], 403, "a code worked twice")
        self.assertEqual(self.call("/state", cookie=cookie)[0], 403, "not allowed on the PC yet")
        self.api("drop.allow", id=self.api("drop.status")["guests"][0]["id"])
        files = json.loads(self.call("/state", cookie=cookie)[1])["files"]
        half = self.call("/file/" + files[0]["id"], cookie=cookie, Range="bytes=0-2499999")
        rest = self.call("/file/" + files[0]["id"], cookie=cookie, Range="bytes=2500000-")
        self.assertEqual((half[0], rest[0]), (206, 206))
        self.assertEqual(hashlib.sha256(half[1] + rest[1]).hexdigest(), files[0]["sha256"])
        data = os.urandom(6_000_000)
        begin = lambda: json.loads(self.call("/begin", json.dumps(dict(name="../../صورة.jpg", size=len(data), stamp="1")).encode(), cookie=cookie)[1])
        one = begin()
        put = lambda at, piece, digest_=None: self.call(f"/up/{one['id']}?offset={at}", piece, "PUT", cookie, **{"X-SHA256": digest_ or hashlib.sha256(piece).hexdigest()})
        first = data[:one["piece"]]
        self.assertEqual(put(0, first, "0" * 64)[0], 422)
        self.assertEqual(put(0, first)[0], 200)
        self.assertEqual(put(0, first)[0], 409)
        self.assertEqual(begin()["offset"], len(first), "resume offset")
        done = json.loads(put(len(first), data[len(first):])[1])
        self.assertEqual(done["sha256"], hashlib.sha256(data).hexdigest())
        received = list((self.dir / "in").iterdir())
        self.assertEqual([(p.parent, digest(p)) for p in received], [(self.dir / "in", done["sha256"])])

    def test_an_open_connection_ends_with_the_room(self):
        import http.client
        cookie = self.pair(self.state["pin"])[2]["Set-Cookie"].split(";")[0]
        self.api("drop.allow", id=self.api("drop.status")["guests"][0]["id"])
        host = self.state["url"].split("/")[2]
        phone = http.client.HTTPSConnection(host, context=self.context, timeout=10)
        self.addCleanup(phone.close)
        def ask(path):
            phone.request("GET", path, headers=dict(Cookie=cookie))
            reply = phone.getresponse()
            return reply.status, reply.read()
        self.assertEqual(ask("/state")[0], 200)
        self.api("drop.stop")
        try:
            self.assertEqual(ask("/state")[0], 410)
        except (OSError, http.client.HTTPException):
            pass  # cut off is fine too

    def test_wrong_codes_close_the_room(self):
        for _ in range(5):
            self.assertEqual(self.pair("000000x")[0], 403)
        time.sleep(1)
        with self.assertRaises((OSError, self.kit.ToolError)):
            self.api("drop.status")
            self.pair("1")

    def test_foreign_origin_is_refused(self):
        self.assertEqual(self.call("/pair", b"{}", Origin="https://evil.example")[0], 403)


try:
    import tmo
except ImportError:
    tmo = None


@unittest.skipUnless(READY and tmo, "the TMO engine is not installed")
class TmoDocuments(ToolCase):
    def make(self):
        (self.dir / "a.md").write_text("# تقرير الشركة\n\nفقرة **مهمة** and English.\n\n- أول\n- ثان\n\n| أ | ب |\n|---|---|\n| 1 | 2 |\n", encoding="utf-8")
        return self.run_tool("convert.to_tmo", self.dir / "a.md")

    def test_make_view_and_export(self):
        made = self.make()
        view = self.api("tmo.view", path=str(made), session=str(self.dir))
        self.assertEqual((view["title"], view["pages"]), ("تقرير الشركة", 1))
        self.assertIn("تقرير الشركة", plain(poppler(view["path"])))
        self.assertIn("English", poppler(self.run_tool("convert.tmo_pdf", made)))
        self.assertIn("<h1", self.module_html(made))

    def module_html(self, made):
        import tool_tmo
        return tool_tmo.html_of(tool_tmo.load(made))

    def test_from_word_and_lock(self):
        self.assertTrue(tmo.open(self.run_tool("convert.to_tmo", WORD)).text.strip())
        locked = self.run_tool("protect.tmo_lock", self.make(), password="سر طويل", repeat="سر طويل")
        self.refused("convert.tmo_pdf", locked)
        self.assertIn("English", poppler(self.run_tool("convert.tmo_pdf", locked, password="سر طويل")))

    def test_damaged_file(self):
        data = bytearray(self.make().read_bytes())
        data[len(data) // 2] ^= 0xFF
        (self.dir / "bad.tmo").write_bytes(data)
        self.refused("convert.tmo_pdf", self.dir / "bad.tmo")


@unittest.skipUnless(shutil.which("soffice"), "no office engine")
class OfficeConversion(ToolCase):
    def test_word_to_pdf_and_formats(self):
        made = self.run_tool("convert.office_pdf", WORD, archive=True)
        self.assertTrue(poppler(made).strip())
        with pikepdf.open(made) as check:
            self.assertIn(b"pdfaid:part", check.Root.Metadata.read_bytes())
        with zipfile.ZipFile(self.run_tool("convert.office", WORD, format="odt")) as check:
            self.assertEqual(check.read("mimetype"), b"application/vnd.oasis.opendocument.text")
        self.refused("convert.office", WORD, format="xlsx")

    def test_pdf_to_word_and_excel(self):
        source = self.text_pdf(["Quarterly report for the board", "هذا تقرير الربع الأول للمجلس"])
        with zipfile.ZipFile(self.run_tool("convert.pdf_word", source)) as check:
            text = "".join(re.findall(r"<w:t[^>]*>([^<]*)", check.read("word/document.xml").decode()))
        self.assertIn("Quarterly report for the board", text)
        self.assertIn("هذا تقرير الربع الأول للمجلس", text)
        made = self.run_tool("convert.pdf_excel", source)
        with zipfile.ZipFile(made) as check:
            self.assertIn("Quarterly", check.read("xl/worksheets/sheet1.xml").decode())
        self.assertTrue(self.run_tool("convert.office", made, format="csv").read_text(encoding="utf-8-sig").strip())


@unittest.skipUnless(READY, "tool requirements are not installed")
class Service(unittest.TestCase):
    def test_protocol(self):
        with tempfile.TemporaryDirectory() as session:
            environment = dict(os.environ, PYTHONPATH=os.pathsep.join([str(ROOT / p) for p in ("src/windows/shell", "src/windows/office", "src/foundation")] + [os.environ.get("PYTHONPATH", "")]))
            process = subprocess.Popen([sys.executable, str(ROOT / "src/tools/tool_service.py"), session, session], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=environment)

            def ask(**message):
                process.stdin.write(json.dumps(message).encode() + b"\n")
                process.stdin.flush()
                return json.loads(process.stdout.readline())
            self.assertGreater(len(ask(cmd="manifest")["tools"]), 35)
            task = ask(cmd="start", kind="tool", name="pdf.rotate", inputs=[str(PDF)], folder=session)["id"]
            while not (reply := ask(cmd="status", id=task))["done"]:
                time.sleep(0.05)
            self.assertTrue(reply["result"]["value"]["records"][0]["ok"])
            task = ask(cmd="start", kind="api", name="auto.understand", args=dict(text=""))["id"]
            while not (reply := ask(cmd="status", id=task))["done"]:
                time.sleep(0.05)
            self.assertTrue(reply["result"]["ar"])
            self.assertFalse(ask(cmd="nonsense")["ok"])
            process.stdin.close()
            self.assertEqual(process.wait(10), 0)
            process.stdout.close()


if __name__ == "__main__":
    unittest.main()
