"""Conversions through the bundled office engine, in a private profile."""
import contextlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from toolkit import OPS, ToolError, op, param, scratch

WRITER = (".docx", ".odt", ".rtf", ".doc", ".txt", ".html", ".htm")
CALC = (".xlsx", ".ods", ".xls", ".csv")
IMPRESS = (".pptx", ".odp", ".ppt")
OFFICE = (*WRITER, *CALC, *IMPRESS)
FILTERS = {
    "docx": "docx:MS Word 2007 XML", "odt": "odt:writer8", "rtf": "rtf:Rich Text Format", "doc": "doc:MS Word 97",
    "txt": "txt:Text (encoded):UTF8", "html": "html:HTML (StarWriter):EmbedImages", "xlsx": "xlsx:Calc MS Excel 2007 XML", "ods": "ods:calc8",
    "xls": "xls:MS Excel 97", "csv": "csv:Text - txt - csv (StarCalc):44,34,76,1,,0,false,true,false", "pptx": "pptx:Impress MS PowerPoint 2007 XML",
    "odp": "odp:impress8", "ppt": "ppt:MS PowerPoint 97",
}
program = None  # set by the service to runtime/program


def engine():
    if program:
        name = "soffice.com" if os.name == "nt" else "soffice"
        return Path(program) / name
    return "soffice"


def check(source):
    from session_files import FORMATS, OFFICE_TEMPLATES, validate_editable
    if source.suffix.lower() in FORMATS.keys() | OFFICE_TEMPLATES.keys() and source.suffix.lower() != ".txt":
        validate_editable(source)


warm, using = None, threading.Lock()


def new_home():
    home = tempfile.TemporaryDirectory(prefix="modocs-office-", ignore_cleanup_errors=True)
    settings = Path(home.name) / "user"
    settings.mkdir()
    (settings / "registrymodifications.xcu").write_text(SETTINGS, encoding="utf-8")
    return home


@contextlib.contextmanager
def profile_home(fresh=False):
    """Starting the engine with a new profile takes as long as the conversion itself, so one is kept warm.
    A second conversion at the same time, or one after a failure, gets a new profile."""
    global warm
    if fresh or not using.acquire(blocking=False):
        with new_home() as name:
            yield Path(name)
        return
    try:
        warm = warm or new_home()
        yield Path(warm.name)
    except BaseException:
        warm.cleanup()
        warm = None
        raise
    finally:
        using.release()


def launch(job, profile, staged, output, kind, extra, timeout):
    """One start of the engine for one or more files, with macros off and no link updates."""
    command = [str(engine()), "-env:UserInstallation=" + profile.resolve().as_uri(), "--headless", "--norestore", "--nolockcheck",
               "--nofirststartwizard", *(extra or []), "--convert-to", kind, "--outdir", str(output), *map(str, staged)]
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               cwd=program or None, **({"creationflags": 0x08000000} if os.name == "nt" else {}))
    started = time.monotonic()
    try:
        while process.poll() is None:
            waited = time.monotonic() - started
            job.step(min(0.95, waited / (waited + 12)))
            if waited > timeout:
                raise ToolError("The conversion took too long and was stopped.", "استغرق التحويل وقتًا طويلًا وتم إيقافه.")
            time.sleep(0.05)
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()


def convert(job, source, target, kind, folder, extra=None, timeout=240):
    """Convert one file, or take it from the group that was converted ahead."""
    done = ready.pop(mark(source, kind), None)
    if done:
        shutil.move(done, target)
        return
    check(source)
    staged = Path(folder) / ("input" + source.suffix.lower())
    staged.write_bytes(source.read_bytes())
    output = Path(folder) / "output"
    output.mkdir(exist_ok=True)
    for attempt in range(2):  # The second time with a new profile, in case the warm one was the reason.
        with profile_home(fresh=attempt > 0) as profile:
            launch(job, profile, [staged], output, kind, extra, timeout)
        results = [f for f in output.iterdir() if f.is_file()]
        if len(results) == 1 and results[0].stat().st_size:
            shutil.move(results[0], target)  # the document may be on another drive
            return
    raise ToolError(f"{source.name} could not be converted to this type.", f"تعذر تحويل {source.name} إلى هذا النوع.")


GROUP = 12
ready = {}  # Results waiting for convert(), by the exact file they were made from.


def mark(source, kind):
    info = source.stat()
    return str(source), info.st_size, info.st_mtime_ns, kind


@contextlib.contextmanager
def ahead(job, sources, plan):
    """Convert files of one kind together: starting the engine costs far more than a document.
    A file that does not come out is simply converted alone later, with its own message."""
    groups = {}
    for source in sources:
        try:
            check(source)
            groups.setdefault(plan(source), []).append(source)
        except Exception:  # Whatever is wrong with it is reported when its own turn comes.
            continue
    marks = []
    with scratch() as folder:
        try:
            for number, ((kind, extra), files) in enumerate(groups.items()):
                if len(files) < 2:
                    continue
                inputs, output = Path(folder) / f"in{number}", Path(folder) / f"out{number}"
                inputs.mkdir()
                output.mkdir()
                staged = []
                for index, source in enumerate(files):
                    staged.append(inputs / f"{index}{source.suffix.lower()}")
                    shutil.copyfile(source, staged[-1])
                before = [mark(source, kind) for source in files]
                try:
                    with profile_home() as profile:
                        launch(job, profile, staged, output, kind, list(extra), 120 + 30 * len(files))
                except ToolError:
                    pass
                for index in range(len(files)):
                    made = next((f for f in output.glob(f"{index}.*") if f.stat().st_size), None)
                    if made:
                        ready[before[index]] = made
                        marks.append(before[index])
            yield
        finally:
            for item in marks:
                ready.pop(item, None)


SETTINGS = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="DisableMacrosExecution" oor:op="fuse"><value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="DisableActiveContent" oor:op="fuse"><value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="BlockUntrustedRefererLinks" oor:op="fuse"><value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Writer/Content/Update"><prop oor:name="Link" oor:op="fuse"><value>0</value></prop></item>
<item oor:path="/org.openoffice.Office.Calc/Content/Update"><prop oor:name="Link" oor:op="fuse"><value>1</value></prop></item>
</oor:items>"""


@op("convert.office_pdf", "Word, Excel or PowerPoint to PDF", "وورد أو إكسل أو باوربوينت إلى PDF", "Also for OpenDocument, RTF and text", "وأيضًا OpenDocument وRTF والنصوص",
    OFFICE, ".pdf", [param("archive", "bool", "Long-term archive copy (PDF/A-2b)", "نسخة للحفظ الطويل (PDF/A-2b)", False)], suffix="PDF")
def office_pdf(job, source, target, p):
    with scratch() as folder:
        convert(job, source, target, pdf_plan(p)(source)[0], folder)


def pdf_plan(p):
    def plan(source):
        ext = source.suffix.lower()
        family = "writer" if ext in WRITER else "calc" if ext in CALC else "impress"
        return f"pdf:{family}_pdf_Export" + (':{"SelectPdfVersion":{"type":"long","value":"2"}}' if p["archive"] else ""), ()
    return plan


OPS["convert.office_pdf"]["ahead"] = lambda job, sources, p: ahead(job, sources, pdf_plan(p))


CHOICES = [["docx", "Word (.docx)", "وورد (‎.docx)"], ["odt", "OpenDocument text (.odt)", "نص OpenDocument (‎.odt)"], ["rtf", "Rich text (.rtf)", "نص منسق (‎.rtf)"],
           ["doc", "Old Word (.doc)", "وورد قديم (‎.doc)"], ["html", "Web page (.html)", "صفحة ويب (‎.html)"], ["txt", "Plain text (.txt)", "نص عادي (‎.txt)"],
           ["xlsx", "Excel (.xlsx)", "إكسل (‎.xlsx)"], ["ods", "OpenDocument sheet (.ods)", "جدول OpenDocument (‎.ods)"], ["xls", "Old Excel (.xls)", "إكسل قديم (‎.xls)"], ["csv", "CSV, first sheet", "CSV للورقة الأولى"],
           ["pptx", "PowerPoint (.pptx)", "باوربوينت (‎.pptx)"], ["odp", "OpenDocument slides (.odp)", "عرض OpenDocument (‎.odp)"], ["ppt", "Old PowerPoint (.ppt)", "باوربوينت قديم (‎.ppt)"]]


@op("convert.office", "Change office file type", "تغيير نوع ملف أوفيس", "For example .doc to .docx, or .xls to .xlsx", "مثل ‎.doc إلى ‎.docx أو ‎.xls إلى ‎.xlsx",
    OFFICE, "param", [param("format", "choice", "New type", "النوع الجديد", "docx", choices=CHOICES)], suffix="converted")
def office(job, source, target, p):
    ext, kind = source.suffix.lower(), p["format"]
    for family, targets in ((WRITER, ("docx", "odt", "rtf", "doc", "html", "txt")), (CALC, ("xlsx", "ods", "xls", "csv")), (IMPRESS, ("pptx", "odp", "ppt"))):
        if ext in family:
            if kind not in targets:
                raise ToolError(f"{source.name} cannot become .{kind}. Choose a type of the same kind.", f"لا يمكن تحويل {source.name} إلى ‎.{kind}‎. اختر نوعًا من نفس الفئة.")
            break
    with scratch() as folder:
        plan = office_plan(p)(source)
        convert(job, source, target, plan[0], folder, list(plan[1]))


def office_plan(p):
    return lambda source: (FILTERS[p["format"]], ("--infilter=Text (encoded):UTF8",) if source.suffix.lower() == ".txt" else ())


OPS["convert.office"]["ahead"] = lambda job, sources, p: ahead(job, sources, office_plan(p))


@op("convert.pdf_word", "PDF to Word", "PDF إلى وورد", "Keeps the text and simple structure. Complex layouts change", "يحافظ على النص والبنية البسيطة. التصميم المعقد يتغير",
    (".pdf",), ".docx", suffix="Word")
def pdf_word(job, source, target, p):
    from tool_tmo import pdf_html
    with scratch() as folder:
        page = Path(folder) / "text.html"
        page.write_text(pdf_html(source), encoding="utf-8")
        (Path(folder) / "work").mkdir()
        convert(job, page, target, FILTERS["docx"], Path(folder) / "work", ["--infilter=HTML (StarWriter)"])


@op("convert.pdf_excel", "PDF tables to Excel", "جداول PDF إلى إكسل", "Best for tables with clear columns", "الأفضل للجداول ذات الأعمدة الواضحة",
    (".pdf",), ".xlsx", suffix="Excel")
def pdf_excel(job, source, target, p):
    """Rebuild rows and columns from word positions."""
    import re
    import zipfile
    from xml.sax.saxutils import escape
    from tool_pdf import pdfium_open
    from tool_redact import words_of
    sheets = []
    with pdfium_open(source) as document:
        for index in range(len(document)):
            job.step(index / len(document))
            page = document[index]
            sheets.append(table(words_of(page)))
            page.close()
    if not any(sheets):
        raise ToolError("This PDF has no readable text. A scan needs OCR first.", "لا يوجد نص مقروء في الملف. المسح الضوئي يحتاج إلى OCR أولًا.")

    def cell(row, column, value):
        name = ""
        number = column + 1
        while number:
            number, rest = divmod(number - 1, 26)
            name = chr(65 + rest) + name
        ref = f'{name}{row + 1}'
        plain = value.replace(",", "")
        if re.fullmatch(r"-?(0|[1-9]\d{0,14})(\.\d+)?", plain):
            return f'<c r="{ref}"><v>{plain}</v></c>'
        return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{escape(value)}</t></is></c>'
    main = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    rels = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as book:
        count = range(1, len(sheets) + 1)
        book.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>' + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in count) + "</Types>")
        book.writestr("_rels/.rels", f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{rels}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        book.writestr("xl/workbook.xml", f'<?xml version="1.0" encoding="UTF-8"?><workbook {main} xmlns:r="{rels}"><sheets>' + "".join(f'<sheet name="Page {i}" sheetId="{i}" r:id="rId{i}"/>' for i in count) + "</sheets></workbook>")
        book.writestr("xl/_rels/workbook.xml.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + "".join(f'<Relationship Id="rId{i}" Type="{rels}/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in count) + "</Relationships>")
        for i, rows in zip(count, sheets):
            body = "".join(f'<row r="{r + 1}">' + "".join(cell(r, c, v) for c, v in enumerate(row) if v) + "</row>" for r, row in enumerate(rows))
            right = any("\u0600" <= ch <= "\u06ff" for row in rows for v in row for ch in v)
            book.writestr(f"xl/worksheets/sheet{i}.xml", f'<?xml version="1.0" encoding="UTF-8"?><worksheet {main}><sheetViews><sheetView {"rightToLeft=" + chr(34) + "1" + chr(34) if right else ""} workbookViewId="0"/></sheetViews><sheetData>{body}</sheetData></worksheet>')


def table(words):
    from tool_overlay import rtl
    lines = []
    for text, box in sorted(words, key=lambda w: ((w[1][1] + w[1][3]) / 2, w[1][0])):
        middle = (box[1] + box[3]) / 2
        if lines and abs(lines[-1][0] - middle) < max(3, (box[3] - box[1]) * 0.4):
            lines[-1][1].append((text, box))
        else:
            lines.append([middle, [(text, box)]])
    cells = []
    for _, line in lines:
        line.sort(key=lambda w: w[1][0])
        row = []
        for text, box in line:
            size = box[3] - box[1]
            if row and box[0] - row[-1][1][2] < size * 0.75:
                row[-1][0].append(text)
                row[-1][1][2] = box[2]
            else:
                row.append([[text], list(box)])
        cells.append(row)
    edges = []
    for row in cells:
        for _, box in row:
            for edge in edges:
                if box[0] < edge[1] and edge[0] < box[2]:
                    if len(row) > 1:
                        edge[0], edge[1] = min(edge[0], box[0]), max(edge[1], box[2])
                    break
            else:
                edges.append([box[0], box[2]])
    edges.sort()
    if any(rtl(t) for row in cells for texts, _ in row for t in texts):
        edges.reverse()
    result = []
    for row in cells:
        values = [""] * len(edges)
        for texts, box in row:
            place = next(i for i, e in enumerate(edges) if box[0] < e[1] and e[0] < box[2])
            joined = " ".join(reversed(texts) if rtl(" ".join(texts)) else texts)
            values[place] = (values[place] + " " + joined).strip()
        result.append(values)
    return result
