#!/usr/bin/env python3
"""Damages real files at random and gives them to every tool.

A tool may finish or refuse with a readable message. It may not crash the service, hang, leave staging
files, change its input or fail with an unexplained error.
Usage: fuzz_tools.py SECONDS [SEED]   (PYTHONPATH must contain src/tools and its packages)
"""
import json
import multiprocessing
import os
import random
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "tools"))
LIMIT = 90
OURS = (MemoryError, RecursionError, TypeError, AttributeError, LookupError, NameError, AssertionError, ArithmeticError)
SKIP = {"file.backup", "convert.office", "convert.office_pdf"}  # no document input, or run by the separate Office engine
GIVEN = {"pages": "1", "text": "سري", "password": "pass-word-1", "repeat": "pass-word-1", "terms": "the"}


def seeds(folder):
    import tool_service
    import toolkit
    from PIL import Image
    tool_service.load()
    fixtures = ROOT / "tests" / "fixtures"
    made = [*(fixtures / "pdf").glob("*.pdf"), *(fixtures / "windows-engine").iterdir(), fixtures / "report-ar.tmo", *(fixtures / "windows-slides").glob("*.odp")]
    picture = Image.effect_noise((180, 120), 60).convert("RGB")
    for kind in ("png", "jpg", "webp", "tif", "bmp", "gif"):
        picture.save(folder / f"p.{kind}")
        made.append(folder / f"p.{kind}")
    (folder / "t.txt").write_text("the نص\n" * 40, encoding="utf-8")
    (folder / "t.json").write_text(json.dumps({"a": [1, {"b": "the"}]}))
    (folder / "t.xml").write_text("<a><b c='1'>the</b></a>")
    (folder / "t.md").write_text("# the\n\n* one\n\n| a | b |\n|---|---|\n| 1 | 2 |\n")
    (folder / "t.html").write_text("<h1>the</h1><p>one <b>two</b></p><script>1</script>")
    made += [folder / f"t.{kind}" for kind in ("txt", "json", "xml", "md", "html")]
    for number in range(3):
        record = toolkit.run("archive.create", [str(folder / "t.txt"), str(folder / "p.png")], str(folder), {"format": [c[0] for c in option(toolkit, "archive.create", "format")][number]})[0]
        made.append(Path(record["output"]))
    return [p for p in made if p.is_file()]


def option(toolkit, key, name):
    return next(p["choices"] for t in toolkit.manifest()["tools"] if t["key"] == key for p in t["params"] if p["name"] == name)


def damage(data, dice):
    data = bytearray(data)
    for _ in range(dice.choice((1, 1, 2, 6, 30))):
        if not data:
            break
        at, kind = dice.randrange(len(data)), dice.randrange(7)
        if kind == 0:
            data[at] ^= 1 << dice.randrange(8)
        elif kind == 1:
            data[at:at + 4] = dice.choice((b"\xff\xff\xff\xff", b"\0\0\0\0", b"\x7f\xff\xff\xff", b"\x80\0\0\0"))
        elif kind == 2:
            del data[at:at + dice.randrange(1, 400)]
        elif kind == 3:
            data[at:at] = data[at:at + dice.randrange(1, 400)] * dice.choice((1, 3, 40))
        elif kind == 4:
            del data[at:]
        elif kind == 5:
            data[at:at + 8] = dice.randbytes(8)
        else:
            digits = [i for i in range(at, min(at + 600, len(data))) if 48 <= data[i] < 58]
            for i in digits[:dice.randrange(1, 9)]:
                data[i] = dice.randrange(48, 58)
    return bytes(data)


def worker(folder, seed, until, line):
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (6 << 30, 6 << 30))
    import tool_service
    import toolkit
    tool_service.load()
    os.environ["TMPDIR"] = str(folder)
    dice = random.Random(seed)
    files = sorted(Path(folder, "seeds").iterdir())
    tools = [t for t in toolkit.manifest()["tools"] if t["key"] not in SKIP and t["inputs"]]
    while time.time() < until:
        source = dice.choice(files)
        fitting = [t for t in tools if "*" in t["inputs"] or source.suffix.lower() in t["inputs"]]
        if not fitting:
            continue
        tool = dice.choice(fitting)
        with tempfile.TemporaryDirectory(dir=folder) as place:
            path = Path(place, "case" + source.suffix)
            data = damage(source.read_bytes(), dice)
            path.write_bytes(data)
            names = {p["name"]: GIVEN[p["name"]] for p in tool["params"] if p["name"] in GIVEN}
            if any(p["type"] == "file" and p.get("required") for p in tool["params"]):
                continue
            line.send(("start", tool["key"], str(path), time.time()))
            problem = ""
            try:
                toolkit.run(tool["key"], [str(path)], place, names)
            except toolkit.ToolError:
                pass
            except OURS as error:  # a reader's own error is explained to the person as a damaged file; these are not
                where = traceback.extract_tb(error.__traceback__)
                last = [f for f in where if "/src/tools/" in f.filename][-1]
                problem = f"{type(error).__name__}: {error} at {Path(last.filename).name}:{last.lineno}, raised in {Path(where[-1].filename).name}:{where[-1].lineno}"
            except Exception:  # noqa: BLE001
                pass
            if path.read_bytes() != data:
                problem = "input changed"
            if list(Path(place).glob(".modocs-*")):
                problem = problem or "staging left behind"
            if problem:
                keep(folder, tool["key"], path, problem)
            line.send(("done", tool["key"], problem, time.time()))
    line.send(("end", "", "", 0))


def keep(folder, key, path, problem):
    target = Path(folder, "kept")
    target.mkdir(exist_ok=True)
    name = f"{key}-{len(list(target.iterdir()))}{Path(path).suffix}"
    shutil.copy(path, target / name)
    with open(Path(folder, "problems.txt"), "a", encoding="utf-8") as log:
        log.write(f"{key}\t{name}\t{problem[:300]}\n")


def main():
    seconds, seed = int(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 1
    folder = Path(tempfile.mkdtemp(prefix="modocs-fuzz-"))
    (folder / "made").mkdir()
    (folder / "seeds").mkdir()
    for number, path in enumerate(seeds(folder / "made")):
        shutil.copy(path, folder / "seeds" / f"{number:02}{path.suffix}")
    until, count, bad, turn = time.time() + seconds, 0, 0, 0
    lanes = []
    while lanes or time.time() < until:
        while len(lanes) < (os.cpu_count() or 2) and time.time() < until:
            here, there = multiprocessing.Pipe()
            process = multiprocessing.get_context("spawn").Process(target=worker, args=(str(folder), seed * 1000 + turn, until, there), daemon=True)
            process.start()
            there.close()
            lanes.append([process, here, None])
            turn += 1
        for lane in list(lanes):
            process, line, current = lane
            try:
                while line.poll(0.05):
                    event = line.recv()
                    if event[0] == "start":
                        lane[2] = current = event
                    elif event[0] == "done":
                        count, bad, lane[2], current = count + 1, bad + bool(event[2]), None, None
                    else:
                        raise EOFError
                if current and time.time() - current[3] > LIMIT:
                    keep(folder, current[1], current[2], f"no answer in {LIMIT} s")
                    bad += 1
                    process.kill()
                    lanes.remove(lane)
            except EOFError:
                process.join(5)
                if current:
                    if os.path.exists(current[2]):
                        keep(folder, current[1], current[2], f"the process ended with code {process.exitcode}")
                    bad += 1
                lanes.remove(lane)
    print(f"{count} damaged files, {bad} problems, seed {seed}, kept in {folder}")
    problems = folder / "problems.txt"
    if problems.exists():
        print(problems.read_text(encoding="utf-8"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
