"""Runs the MoDocs tools inside the phone application's own Python.

The tools are the same files the Windows application uses. This module supplies what a phone lacks
and turns each request from the screen into one call.
"""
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

HOME = Path("/work")
SESSION = HOME / "session"
# These need an engine that is not in the phone application yet, so the screen does not offer them.
ABSENT = ("convert.office_pdf", "convert.office", "convert.pdf_word", "convert.pdf_excel", "convert.to_tmo", "convert.tmo_pdf",
          "convert.tmo_word", "protect.tmo_lock", "scan.searchable", "scan.text", "archive.extract", "archive.create", "archive.test",
          "file.backup")
MODULES = ("tool_pdf", "tool_pdf_edit", "tool_redact", "tool_text", "tool_image", "tool_scan", "tool_protect", "tool_rescue", "tool_files",
           "tool_vault", "automation")
tell = None  # set by the page: tell(fraction, note)


def start(progress):
    global tell, toolkit
    tell = progress
    SESSION.mkdir(parents=True, exist_ok=True)
    import toolkit as kit
    toolkit = kit
    for name in MODULES:
        __import__(name)
    found = toolkit.manifest()
    found["tools"] = [tool for tool in found["tools"] if tool["key"] not in ABSENT]
    return json.dumps(found, ensure_ascii=False)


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
    if HOME in path.parents:
        shutil.rmtree(path, ignore_errors=True) if path.is_dir() else path.unlink(missing_ok=True)
