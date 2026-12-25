"""Opt-in GUI diagnostic events. Excludes paths, document text and key values."""
from contextlib import contextmanager
import faulthandler
import json
import os
import time


DIRECTORY = os.environ.get("MODOCS_GUI_DIAGNOSTICS")
ENABLED = bool(DIRECTORY)


def trace(stage, **values):
    if ENABLED:
        with open(os.path.join(DIRECTORY, "engine.jsonl"), "a", encoding="utf-8") as stream:
            stream.write(json.dumps(dict(stage=stage, pid=os.getpid(), time=time.time(), **values)) + "\n")


@contextmanager
def stall_report(command, seconds=5):
    """Record where a request is waiting when the engine does not answer in time."""
    if not ENABLED:
        yield
        return
    with open(os.path.join(DIRECTORY, "engine-stall.txt"), "a", encoding="utf-8") as stream:
        before = stream.tell()
        faulthandler.dump_traceback_later(seconds, file=stream)
        try:
            yield
        finally:
            faulthandler.cancel_dump_traceback_later()
        stream.seek(0, os.SEEK_END)
        if stream.tell() != before:
            stream.write("Request: " + command + "\n")
