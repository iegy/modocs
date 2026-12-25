"""One private worker for every MoDocs tool. JSON lines over inherited pipes.

start -> job id, status -> progress or result, cancel. PDFium is not safe on
two threads, so heavy work is queued; room, vault-state and run-progress calls
answer at once.
"""
import json
import os
from pathlib import Path
import queue
import sys
import threading
import uuid

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "controller")]

import toolkit
from toolkit import APIS, Cancelled, Job, ToolError, describe

QUICK = {"drop.status", "drop.allow", "drop.offer", "drop.withdraw", "drop.stop", "vault.state", "vault.lock", "auto.pause", "auto.progress", "auto.watch", "auto.recipes", "auto.history"}
MODULES = ("tool_pdf", "tool_pdf_edit", "tool_redact", "tool_office", "tool_tmo", "tool_text", "tool_image", "tool_scan", "tool_archive", "tool_protect", "tool_rescue", "tool_files", "tool_vault", "tool_drop", "automation")
heavy = threading.Lock()


def load():
    for name in MODULES:
        __import__(name)


class Task:
    def __init__(self, request):
        self.job, self.request, self.done, self.result = Job(), request, False, None

    def work(self):
        try:
            request = self.request
            if request["kind"] == "tool":
                value = dict(records=toolkit.run(request["name"], request.get("inputs") or [], request.get("folder"), request.get("params"), self.job, "skip"))
            else:
                arguments = dict(request.get("args") or {})
                if request["name"] == "auto.watch":
                    arguments["busy"] = heavy
                value = APIS[request["name"]](self.job, **arguments)
            self.result = dict(ok=True, value=value)
        except Cancelled:
            self.result = dict(ok=False, cancelled=True, en="Cancelled", ar="أُلغيت العملية")
        except Exception as error:
            if os.environ.get("MODOCS_TOOLS_TRACE"):
                import traceback
                traceback.print_exc(file=sys.stderr)
            en, ar = describe(error)
            self.result = dict(ok=False, cancelled=False, en=en, ar=ar)
        self.done = True


def main():
    if os.name == "nt":
        from worker import contain_process_tree
        contain_process_tree()
    program, session = sys.argv[1], sys.argv[2]
    root = here.parent
    load()
    import tool_archive
    import tool_office
    import tool_scan
    if (Path(program) / ("soffice.exe" if os.name == "nt" else "soffice")).exists():
        tool_office.program = program
    for module, name in ((tool_archive, "7zip"), (tool_scan, "tesseract")):
        if (here / name).is_dir():
            module.folder = str(here / name)
    tasks, line = {}, queue.Queue()

    def worker():
        while True:
            task = line.get()
            with heavy:
                if task.job.stopped:
                    task.result, task.done = dict(ok=False, cancelled=True, en="Cancelled", ar="أُلغيت العملية"), True
                else:
                    task.work()
    threading.Thread(target=worker, daemon=True).start()
    output = sys.stdout
    sys.stdout = sys.stderr
    for text in sys.stdin.buffer:
        try:
            request = json.loads(text)
            command = request["cmd"]
            if command == "manifest":
                reply = toolkit.manifest()
            elif command == "start":
                if request["kind"] == "api":
                    request.setdefault("args", {}).setdefault("session", session)
                task = Task(request)
                ident = uuid.uuid4().hex
                tasks[ident] = task
                if request["name"] in QUICK:
                    threading.Thread(target=task.work, daemon=True).start()
                else:
                    line.put(task)
                reply = dict(id=ident)
            elif command == "status":
                task = tasks[request["id"]]
                reply = dict(done=task.done, fraction=task.job.fraction, note=task.job.note)
                if task.done:
                    reply["result"] = task.result
                    del tasks[request["id"]]
            elif command == "cancel":
                if request["id"] in tasks:
                    tasks[request["id"]].job.stopped = True
                reply = {}
            else:
                raise ValueError("Unknown command")
            message = dict(ok=True, **reply)
        except Exception as error:
            message = dict(ok=False, error=type(error).__name__)
        output.write(json.dumps(message) + "\n")
        output.flush()
    APIS["drop.stop"](Job())
    os._exit(0)


if __name__ == "__main__":
    main()
