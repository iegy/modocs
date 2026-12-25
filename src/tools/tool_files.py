"""Mo Batch: rename, organise and find duplicate files, plus local search.
Nothing changes before the person has seen the plan, and every change is
journalled so it can be undone."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time
import uuid

from toolkit import RESERVED, ToolError, api, move_new, op, param, regular_file, safe_name, unused, open_picture


def journals():
    from tool_vault import root
    folder = root / "Journals"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def taken_at(path):
    """Photo capture time when present, else the file's own time."""
    if path.suffix.lower() in (".jpg", ".jpeg", ".tif", ".tiff", ".png", ".webp"):
        try:
            from PIL import Image
            with open_picture(path) as image:
                exif = image.getexif()
                value = exif.get_ifd(0x8769).get(0x9003) or exif.get(0x0132)
            if value:
                return datetime.datetime.strptime(str(value).strip("\0 "), "%Y:%m:%d %H:%M:%S").timestamp()
        except (OSError, ValueError, SyntaxError):
            pass
    return path.stat().st_mtime


def natural(text):
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", text.casefold())]


def letters(number, arabic=False):
    if arabic:
        base = "أبجدهوزحطيكلمنسعفصقرشتثخذضظغ"
    else:
        base = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    out = ""
    while number:
        number, rest = divmod(number - 1, len(base))
        out = base[rest] + out
    return out or base[0]


@api("batch.rename")
def rename_plan(job, files, pattern="{name}", find="", replace="", start=1, step=1, digits=3, numerals="western", order="name", case="", **unused):
    """pattern may use {name} {n} {date} {time} {ext} {folder}."""
    paths = [regular_file(f) for f in files]
    keys = dict(name=lambda p: natural(p.name), date=taken_at, size=lambda p: p.stat().st_size, type=lambda p: (p.suffix.lower(), natural(p.name)))
    if order in keys:
        paths.sort(key=keys[order])
    rows, seen = [], {}
    moving = {str(p).casefold() for p in paths}
    for index, path in enumerate(paths):
        number = start + index * step
        if numerals in ("latin", "abjad"):
            count = letters(index + 1, numerals == "abjad")
        else:
            count = str(number).zfill(digits)
            if numerals == "arabic":
                count = count.translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
        name = path.stem.replace(find, replace) if find else path.stem
        moment = datetime.datetime.fromtimestamp(taken_at(path)) if "{date}" in pattern or "{time}" in pattern else None
        for key, value in dict(name=name, n=count, ext=path.suffix[1:], folder=path.parent.name, date=moment.strftime("%Y-%m-%d") if moment else "", time=moment.strftime("%H-%M-%S") if moment else "").items():
            result = (pattern if key == "name" else result).replace("{" + key + "}", value)
        result = {"upper": result.upper(), "lower": result.lower()}.get(case, result)
        problem = None
        if re.search(r'[<>:"/\\|?*\x00-\x1f]', result) or RESERVED.match(result) or not result.strip(" ."):
            problem = ("Windows does not allow this name", "ويندوز لا يسمح بهذا الاسم")
        target = path.with_name(result.rstrip(" .") + path.suffix)
        folded = str(target).casefold()
        if len(target.name) > 240:
            problem = ("The name is too long", "الاسم طويل جدًا")
        elif folded in seen:
            problem = ("Same name as another file in the list", "نفس اسم ملف آخر في القائمة")
        elif folded not in moving and os.path.lexists(target):
            problem = ("A file with this name exists", "يوجد ملف بنفس الاسم")
        seen[folded] = True
        rows.append(dict(source=str(path), target=str(target), same=target.name == path.name, en=problem[0] if problem else "", ar=problem[1] if problem else ""))
    return dict(rows=rows, problems=sum(bool(r["en"]) for r in rows))


@api("batch.organise")
def organise_plan(job, folder, by="type", recursive=False, **unused):
    root = Path(folder)
    if not root.is_dir():
        raise ToolError("Choose a folder.", "اختر مجلدًا.")
    kinds = {"Documents - مستندات": ".doc .docx .odt .rtf .txt .md .tmo", "PDF": ".pdf", "Spreadsheets - جداول": ".xls .xlsx .ods .csv .tsv", "Presentations - عروض": ".ppt .pptx .odp",
             "Pictures - صور": ".jpg .jpeg .png .webp .gif .bmp .tif .tiff .heic .svg", "Video - فيديو": ".mp4 .mkv .mov .avi .webm", "Audio - صوت": ".mp3 .wav .m4a .ogg .flac .opus", "Archives - أرشيف": ".zip .7z .rar .tar .gz", "Books - كتب": ".epub .mobi"}
    rows, seen = [], set()
    for path in sorted(walk(root) if recursive else (p for p in root.iterdir() if plain(p)), key=lambda p: natural(p.name)):
        if by == "type":
            place = next((k for k, v in kinds.items() if path.suffix.lower() in v.split()), "Other - أخرى")
        elif by == "size":
            size = path.stat().st_size
            place = "Large - كبيرة" if size > 100 * 1024**2 else "Medium - متوسطة" if size > 1024**2 else "Small - صغيرة"
        else:
            place = datetime.datetime.fromtimestamp(taken_at(path)).strftime("%Y/%m")
        target = root / place / path.name
        if target == path:
            continue
        number = 2
        while str(target).casefold() in seen or os.path.lexists(target):
            target = root / place / f"{path.stem} ({number}){path.suffix}"
            number += 1
        seen.add(str(target).casefold())
        rows.append(dict(source=str(path), target=str(target), same=False, en="", ar=""))
        if len(rows) >= 50000:
            break
    return dict(rows=rows, problems=0)


def plain(path):
    try:
        info = path.lstat()
    except OSError:
        return False
    return stat.S_ISREG(info.st_mode) and not getattr(info, "st_file_attributes", 0) & (0x400 | 0x4) and not path.name.startswith(".modocs-")


def walk(root):
    for base, folders, files in os.walk(root):
        folders[:] = [f for f in folders if not (Path(base) / f).is_symlink() and not getattr((Path(base) / f).lstat(), "st_file_attributes", 0) & 0x400]
        for name in files:
            path = Path(base) / name
            if plain(path):
                yield path


@api("batch.apply")
def apply(job, rows, title="", **unused):
    """Two-phase moves, so swapped names and case changes work. A failure
    or an interruption is rolled back from the journal."""
    rows = [r for r in rows if r["source"] != r["target"] and not r.get("en")]
    if not rows:
        raise ToolError("There is nothing to change.", "لا يوجد شيء لتغييره.")
    journal = journals() / f"{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:8]}.json"
    steps = [[r["source"], str(Path(r["source"]).with_name(".modocs-" + uuid.uuid4().hex)), r["target"], 0] for r in rows]
    record = dict(title=title, state="working", steps=steps, folders=[])
    write(journal, record)
    log = open(journal.with_suffix(".log"), "a", encoding="ascii")
    try:
        for index, item in enumerate(steps):
            job.step(index / len(steps) / 2)
            move_new(item[0], item[1])
            item[3] = 1
            log.write(f"{index} 1\n")
            log.flush()
        for index, item in enumerate(steps):
            job.step(0.5 + index / len(steps) / 2, Path(item[2]).name)
            parent, missing = Path(item[2]).parent, []
            while not parent.exists():
                missing.append(str(parent))
                parent = parent.parent
            for folder in reversed(missing):
                os.mkdir(folder)
                record["folders"].append(folder)
            move_new(item[1], item[2])
            item[3] = 2
            log.write(f"{index} 2\n")
            log.flush()
    except BaseException:
        log.close()
        undo_steps(record)
        journal.unlink(missing_ok=True)
        journal.with_suffix(".log").unlink(missing_ok=True)
        raise
    log.close()
    record["state"] = "done"
    write(journal, record)
    journal.with_suffix(".log").unlink(missing_ok=True)
    return dict(changed=len(steps), journal=journal.name)


def write(path, record):
    stage = path.with_suffix(".new")
    stage.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
    os.replace(stage, path)


def undo_steps(record):
    """Move everything aside first, so swapped names can return."""
    aside, left = [], 0
    for source, hold, target, state in record["steps"]:
        if os.path.lexists(hold):
            aside.append((hold, source))
        elif state == 2 and os.path.lexists(target):
            move_new(target, hold)
            aside.append((hold, source))
    for hold, source in aside:
        if os.path.lexists(source):
            left += 1  # Something new took the old name; keep both files.
            move_new(hold, unused(Path(source).parent, Path(source).stem, Path(source).suffix))
        else:
            move_new(hold, source)
    for folder in reversed(record.get("folders", [])):
        try:
            os.rmdir(folder)
        except OSError:
            pass
    return left


@api("batch.undo")
def undo(job, journal="", **unused):
    """Undo the last finished change, or repair an interrupted one."""
    folder = journals()
    files = [folder / Path(journal).name] if journal else sorted(folder.glob("*.json"))[::-1]
    for file in files[:1] if journal else files:
        record = json.loads(file.read_text(encoding="utf-8"))
        log = file.with_suffix(".log")
        if log.exists():
            for line in log.read_text().splitlines():
                index, state = map(int, line.split())
                record["steps"][index][3] = state
        left = undo_steps(record)
        file.unlink()
        log.unlink(missing_ok=True)
        return dict(restored=len(record["steps"]) - left, left=left, title=record["title"])
    raise ToolError("There is no change to undo.", "لا يوجد تغيير للتراجع عنه.")


@api("batch.interrupted")
def interrupted(job, **unused):
    return dict(items=[f.name for f in journals().glob("*.json") if json.loads(f.read_text(encoding="utf-8"))["state"] == "working"])


@api("batch.duplicates")
def duplicates(job, folder, **unused):
    """Same size, then same SHA-256, then compared byte by byte."""
    sizes = {}
    for number, path in enumerate(walk(Path(folder))):
        job.check()
        sizes.setdefault(path.stat().st_size, []).append(path)
        if number > 200000:
            break
    groups, candidates = [], [g for s, g in sizes.items() if s and len(g) > 1]
    for index, group in enumerate(candidates):
        job.step(index / len(candidates), group[0].name)
        hashes = {}
        for path in group:
            try:
                with open(path, "rb") as data:
                    hashes.setdefault(hashlib.file_digest(data, "sha256").digest(), []).append(path)
            except OSError:
                continue
        for same in hashes.values():
            exact = [same[0]] + [p for p in same[1:] if equal(same[0], p)]
            if len(exact) > 1:
                exact.sort(key=lambda p: p.stat().st_mtime)
                groups.append(dict(size=exact[0].stat().st_size, files=[str(p) for p in exact]))
    groups.sort(key=lambda g: -g["size"] * (len(g["files"]) - 1))
    return dict(groups=groups[:5000], wasted=sum(g["size"] * (len(g["files"]) - 1) for g in groups))


def equal(a, b):
    with open(a, "rb") as x, open(b, "rb") as y:
        while True:
            p, q = x.read(1024**2), y.read(1024**2)
            if p != q:
                return False
            if not p:
                return True


@api("search.files")
def search(job, folder, query, contents=True, **unused):
    """Names first; then the words inside common documents."""
    from tool_redact import folded
    needle = folded(query.strip())
    if not needle:
        raise ToolError("Write a word to look for.", "اكتب كلمة للبحث عنها.")
    rows, started = [], time.monotonic()
    readable = (".txt", ".md", ".html", ".htm", ".csv", ".json", ".xml", ".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".pdf", ".tmo", ".epub")
    for number, path in enumerate(walk(Path(folder))):
        job.step(0.5, path.name)
        if needle in folded(path.name):
            rows.append(dict(path=str(path), where="name", text=""))
        elif contents and path.suffix.lower() in readable and path.stat().st_size < 30 * 1024**2:
            try:
                text = words(path)
            except Exception:
                continue
            place = folded(text).find(needle)
            if place >= 0:
                begin = max(0, place - 40)
                rows.append(dict(path=str(path), where="inside", text=" ".join(text[begin:begin + 120].split())))
        if len(rows) >= 500 or time.monotonic() - started > 600:
            break
    return dict(rows=rows)


def words(path):
    ext = path.suffix.lower()
    if ext == ".pdf":
        from tool_protect import pdf_text
        return pdf_text(path, 400000)
    if ext == ".tmo":
        from tool_tmo import load
        return load(path).text
    if ext in (".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".epub"):
        from toolkit import bounded_zip
        with bounded_zip(path) as archive:
            names = [n for n in archive.namelist() if re.fullmatch(r"(word/document|xl/sharedStrings|ppt/slides/slide\d+|content)\.xml|.*\.x?html", n)][:400]
            return " ".join(re.sub(r"<[^>]+>", " ", re.sub(r"</(?:a:p|w:p|text:p|si|p|div|h\d|li)>", "\n", archive.read(n).decode("utf-8", "replace"))) for n in names)
    from tool_text import decode
    return decode(path.read_bytes())[0]


@op("file.backup", "Back up a folder with a password", "نسخة احتياطية مشفرة لمجلد", "One encrypted file. Restore it with “Extract an archive”", "ملف واحد مشفر. استرجعه بأداة «فك ضغط أرشيف»",
    (), ".7z", [param("folder", "folder", "Folder to back up", "المجلد المطلوب نسخه", "", required=True), param("password", "password", "Password", "كلمة السر", "", required=True),
                param("repeat", "password", "Repeat the password", "أعد كتابة كلمة السر", "", required=True)], mode="join", suffix="backup", secret=True)
def backup(job, sources, target, p):
    from tool_archive import make
    if p["password"] != p["repeat"]:
        raise ToolError("The two passwords are not the same.", "كلمتا السر غير متطابقتين.")
    folder = Path(p["folder"])
    if not folder.is_dir():
        raise ToolError("Choose a folder.", "اختر مجلدًا.")
    if folder in Path(target).parents:
        raise ToolError("Save the backup outside the folder itself.", "احفظ النسخة خارج المجلد نفسه.")
    make(job, [folder], target, "7z", "5", p["password"], True)
