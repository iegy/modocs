#!/usr/bin/env python3
"""Reads the files MoDocs made on Windows with programs MoDocs does not use for this: Poppler, qpdf, 7-Zip and plain ZIP/XML."""
import difflib
import re
import subprocess
import sys
import unicodedata
import zipfile
from pathlib import Path


def text(path, *options):
    return unicodedata.normalize("NFKC", subprocess.run(["pdftotext", *options, str(path), "-"], check=True, capture_output=True).stdout.decode())


def words(value):
    marks = {c for c in map(chr, range(0x64B, 0x653))} | {"ـ"}
    return [w for w in "".join(c for c in value if c not in marks and unicodedata.category(c) != "Cf").split() if w]


def accuracy(expected, found):
    """Share of the expected characters that were read, whatever the line order."""
    want, got = words(expected), words(found)
    total = sum(map(len, want))
    return sum(max((difflib.SequenceMatcher(None, w, g).ratio() for g in got), default=0) * len(w) for w in want) / total


def check(folder):
    out, results = folder / "outputs", []

    def say(good, what):
        results.append(bool(good))
        print(("ok    " if good else "FAIL  ") + what)

    for pdf in sorted(out.rglob("*.pdf")):
        if pdf.name == "locked.pdf":
            continue
        done = subprocess.run(["qpdf", "--check", str(pdf)], capture_output=True, text=True)
        say(done.returncode in (0, 3), f"qpdf reads {pdf.name}" + ("" if done.returncode == 0 else " with warnings"))
    say(subprocess.run(["pdftotext", str(out / "locked.pdf"), "-"], capture_output=True).returncode != 0, "locked.pdf does not open without its password")
    say(subprocess.run(["pdftotext", "-upw", "افتح يا سمسم 1", str(out / "locked.pdf"), "-"], capture_output=True).returncode == 0, "locked.pdf opens with it")
    for language in ("ar", "en"):
        score = accuracy((out / f"scan-{language}.txt").read_text(encoding="utf-8-sig"), text(out / f"scan-{language}.pdf"))
        say(score > (0.9 if language == "ar" else 0.95), f"scan-{language}.pdf: {score:.1%} of the characters are searchable")
    recipe = text(out / "recipe-057.pdf")
    say("57" in recipe and "MoDocs" in "".join(recipe.split()), "the recipe result has its own text and the watermark")
    kept = set(re.findall(r"line ?(\d+)\b", text(out / "redacted.pdf")))
    say("7" not in kept and len(kept) > 300, f"the redacted line is gone and {len(kept)} others are still there")
    edited, removed = text(out / "pdfedit.pdf"), (out / "pdfedit-removed.txt").read_text(encoding="utf-8-sig").strip()
    say("Changed by MoDocs" in edited, "the rewritten line is real text")
    left = set(re.findall(r"line ?(\d+)\b", edited))
    say(removed.split()[-1] not in left and len(left) > 300, f"the blacked-out line cannot be read or searched and {len(left)} others are still there")
    slanted = [line for line in text(out / "watermark.pdf", "-l", "1").splitlines() if not re.search(r"[0-9A-Za-z]", line)]
    say(sorted("".join(words(" ".join(slanted)))) == sorted("سريللغاية"), "the watermark is text")
    say("Studio" in text(out / "studio.pdf"), "text typed in TMO Studio reaches the PDF")
    with zipfile.ZipFile(out / "privacy.docx") as file:
        say(not any(b"Secret Author" in file.read(n) for n in file.namelist()), "the cleaned document names no author")
    say("نص عربي قديم" in (out / "encoding.txt").read_text(encoding="utf-8-sig"), "old Arabic text was converted to UTF-8")
    for file in sorted(out.glob("archive*")):
        say(subprocess.run(["7z", "t", str(file)], capture_output=True).returncode == 0, f"7-Zip tests {file.name}")
    found = list((out / "rescue-word").iterdir()) + list((out / "rescue-pdf").iterdir())
    say(any(p.stat().st_size > 200 for p in found), "rescued files are not empty: " + ", ".join(p.name for p in found))
    return all(results)


if __name__ == "__main__":
    good = True
    for name in sys.argv[1:]:
        print(f"=== {name}")
        try:
            good &= check(Path(name))
        except (OSError, subprocess.CalledProcessError, KeyError) as error:
            print(f"FAIL  {type(error).__name__}: {error}")
            good = False
    sys.exit(0 if good else 1)
