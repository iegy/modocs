"""Opt-in GUI diagnostic events. Excludes paths, document text and key values."""
import json
import os
import time


DIRECTORY = os.environ.get("MODOCS_GUI_DIAGNOSTICS")
ENABLED = bool(DIRECTORY)


def trace(stage, **values):
    if ENABLED:
        with open(os.path.join(DIRECTORY, "engine.jsonl"), "a", encoding="utf-8") as stream:
            stream.write(json.dumps(dict(stage=stage, pid=os.getpid(), time=time.time(), **values)) + "\n")
