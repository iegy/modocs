"""Time an empty Office profile against a relocated, engine-initialized profile."""
import csv
from pathlib import Path
import shutil
import sys
import tempfile
import time

shell = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(shell), str(shell.parent / "office"), str(shell.parents[1] / "foundation")]
from editor import Editor
from worker import contain_process_tree


def start_and_stop(program, session):
    engine = Editor(program, session)
    try:
        return engine.connection_ms
    finally:
        if not engine.desktop.terminate():
            raise RuntimeError("Empty benchmark desktop vetoed shutdown")
        engine.office.wait(timeout=15)


def main(program, output):
    contain_process_tree()
    with tempfile.TemporaryDirectory() as temp, output.open("x", newline="") as stream:
        root = Path(temp)
        seed = root / "seed"
        seed.mkdir()
        start_and_stop(program, seed)
        rows = csv.writer(stream)
        rows.writerow(["sample", "profile", "copy_ms", "office_connect_ms"])
        for sample in range(1, 11):
            modes = ["fresh", "initialized"] if sample % 2 else ["initialized", "fresh"]
            for mode in modes:
                with tempfile.TemporaryDirectory(dir=root) as folder:
                    session = Path(folder)
                    copy_ms = 0
                    if mode == "initialized":
                        start = time.monotonic()
                        shutil.copytree(seed / "profile", session / "profile")
                        copy_ms = round((time.monotonic() - start) * 1000)
                    elapsed = start_and_stop(program, session)
                    rows.writerow([sample, mode, copy_ms, elapsed])
                    stream.flush()
                    print(f"Empty profile {sample} {mode}: copy {copy_ms} ms, connect {elapsed} ms", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
