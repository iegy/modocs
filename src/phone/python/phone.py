"""Runs the MoDocs tools inside the phone application's own Python.

The tools are the same files the Windows application uses. This module supplies what a phone lacks
and turns each request from the screen into one call.
"""
import asyncio
import errno
import json
import os
from pathlib import Path
import shutil
import sys
import threading


def link(source, target, **_):
    """The tools link a finished file to its name so that nothing is ever overwritten. A private folder needs only the check."""
    if os.path.lexists(target):
        raise FileExistsError(errno.EEXIST, "File exists", target)
    shutil.copyfile(source, target)


if not hasattr(os, "link"):
    os.link = link


class Inline(threading.Thread):
    """There is one thread. Work that a computer does beside the window is finished on the spot."""

    def start(self):
        self._started.set()
        self.run()

    def join(self, timeout=None):
        pass

    def is_alive(self):
        return False


threading.Thread = Inline


class Loop(asyncio.BaseEventLoop):
    """Signing is written as coroutines. The page's own loop cannot run them to their end inside a call, so they get a plain one."""

    def __init__(self):
        super().__init__()
        self._selector = self

    def select(self, timeout):
        return []

    def _process_events(self, events):
        pass

    def _write_to_self(self):
        pass

    def run_in_executor(self, executor, work, *args):
        done = self.create_future()
        try:
            done.set_result(work(*args))
        except Exception as error:
            done.set_exception(error)
        return done


def finish(work, **_):
    outer, loop = asyncio.events._get_running_loop(), Loop()
    asyncio.events._set_running_loop(None)
    try:
        return loop.run_until_complete(work)
    finally:
        loop.close()
        asyncio.events._set_running_loop(outer)


asyncio.run = finish

os.environ["LOCALAPPDATA"] = "/keep"  # where the vault and the earlier versions live
HOME = Path("/work")
SESSION = HOME / "session"
# The two Office conversions are described here and done by the application's document engine.
# This one needs a whole folder, which a phone does not hand over.
ABSENT = ("file.backup",)
MODULES = ("tool_pdf", "tool_pdf_edit", "tool_redact", "tool_text", "tool_image", "tool_scan", "tool_protect", "tool_rescue", "tool_tmo", "tool_office", "tool_files",
           "tool_archive", "tool_vault", "automation")
tell = None  # set by the page: tell(fraction, note)


def recognise(job, image, language, kinds, work, dpi=300):
    """The same recognition as on a computer, by the same engine built for a browser."""
    import io
    import pyodide.ffi
    data = io.BytesIO()
    image.save(data, "PNG", compress_level=1)
    try:
        found = engines.recognise(pyodide.ffi.to_js(data.getbuffer()), language, dpi, "pdf" in kinds)
    except pyodide.ffi.JsException:
        raise toolkit.ToolError("Text recognition could not read this page.", "تعذر التعرف على النص في هذه الصفحة.") from None
    (Path(work) / "out.txt").write_text(found.text, encoding="utf-8")
    if "pdf" in kinds:
        (Path(work) / "out.pdf").write_bytes(found.pdf.to_bytes())


def seven(job, arguments, password=None, cwd=None, output=None, timeout=3600):
    """The same 7-Zip commands. The engine works on copies of the files it is given."""
    import re
    import pyodide.ffi
    lend = [a for a in (a.removeprefix("-i@") for a in arguments) if a.startswith("/") and os.path.exists(a)]
    found = engines.archive(files, pyodide.ffi.to_js([arguments[0], "-sccUTF-8", "-bd", "-y", *arguments[1:]]), password or "", str(cwd or HOME), pyodide.ffi.to_js(lend))
    if found.code not in (0, 1):
        if re.search(r"Wrong password|Enter password|encrypted archive", found.text, re.I):
            raise toolkit.ToolError("This archive is locked. Write the correct password." if not password else "The password is not correct.",
                                    "الأرشيف مقفول. اكتب كلمة السر الصحيحة." if not password else "كلمة السر غير صحيحة.")
        raise toolkit.ToolError("The archive is damaged or its type is not supported.", "الأرشيف تالف أو نوعه غير مدعوم.")
    return found.text


def convert(job, source, target, kind, folder, extra=None, timeout=0):
    """PDF and TMO to Word end here with a page of simple text. Everything else goes to the application's document engine."""
    import small_docx
    if source.suffix != ".html" or not kind.startswith("docx"):
        raise toolkit.ToolError("This conversion is not on the phone yet.", "هذا التحويل غير متاح على الموبايل حتى الآن.")
    small_docx.write(source.read_text(encoding="utf-8"), target)


def start(progress, helpers=None, storage=None):
    global tell, toolkit, engines, files
    engines, files = helpers, storage
    tell = progress
    SESSION.mkdir(parents=True, exist_ok=True)
    import toolkit as kit
    toolkit = kit
    for name in MODULES:
        __import__(name)
    sys.modules["tool_office"].convert = convert
    if engines:
        sys.modules["tool_scan"].recognise, sys.modules["tool_archive"].seven = recognise, seven
    register()
    found = toolkit.manifest()
    found["tools"] = [tool for tool in found["tools"] if tool["key"] not in ABSENT]
    return json.dumps(found, ensure_ascii=False)


def register():
    """Mo Drop's listener is the application's own. Its certificate and its code picture are made here, as on the computer."""
    @toolkit.api("phone.certificate")
    def certificate(job, host, **_):
        import tool_drop
        pem, fingerprint = tool_drop.certificate(host)
        return dict(pem=pem.decode(), fingerprint=fingerprint)

    @toolkit.api("phone.code")
    def code(job, text, **_):
        import segno
        return ["".join("1" if cell else "0" for cell in row) for row in segno.make(text, error="m", micro=False).matrix]


def work(action):
    job = toolkit.Job()
    plain = job.step

    def step(fraction, note=None):
        plain(fraction, note)
        tell(job.fraction, job.note or "")
    job.step = step
    try:
        return json.dumps(dict(ok=True, value=action(job)), ensure_ascii=False, default=str)
    except Exception as error:
        if os.environ.get("MODOCS_TOOLS_TRACE"):
            import traceback
            traceback.print_exc()
        en, ar = toolkit.describe(error)
        return json.dumps(dict(ok=False, en=en, ar=ar), ensure_ascii=False)


def listed(path):
    path = Path(path)
    files = sorted(p for p in path.rglob("*") if p.is_file()) if path.is_dir() else [path]
    return [dict(path=str(p), name=p.name, size=p.stat().st_size) for p in files]


def run(text):
    request = json.loads(text)

    def action(job):
        folder = HOME / "out" / request["batch"]
        folder.mkdir(parents=True)
        records = toolkit.run(request["tool"], request["inputs"], str(folder), request.get("params"), job, "skip")
        for record in records:
            record["files"] = listed(record["output"]) if record.get("ok") and record.get("output") else []
        return records
    return work(action)


def call(text):
    request = json.loads(text)
    return work(lambda job: toolkit.APIS[request["name"]](job, **{"session": str(SESSION), **(request.get("args") or {})}))


def place(name):
    """A new private folder for one incoming file, so names never collide."""
    number = len(os.listdir(HOME / "in")) if (HOME / "in").exists() else 0
    folder = HOME / "in" / str(number)
    folder.mkdir(parents=True)
    return str(folder / (toolkit.safe_name(name) if hasattr(toolkit, "safe_name") else name))


def forget(path):
    path = Path(path)
    if HOME in path.parents or Path("/docs") in path.parents:
        shutil.rmtree(path, ignore_errors=True) if path.is_dir() else path.unlink(missing_ok=True)
