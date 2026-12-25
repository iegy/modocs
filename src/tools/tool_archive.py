"""Mo Archive: ZIP, 7Z, TAR and GZIP, and read-only RAR, through 7-Zip.

Names are checked before anything is written. Extraction goes to a private
folder, links are refused, and only then is the result moved into place.
"""
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import time
import uuid

from toolkit import mark_web, web_mark, RESERVED, Staged, ToolError, api, move_new, op, param, regular_file, safe_name, unused

folder = None  # set by the service to the bundled 7-Zip directory
ARCHIVES = (".zip", ".7z", ".tar", ".gz", ".tgz", ".rar", ".xz", ".bz2", ".cab", ".iso")
MAX_ENTRIES, MAX_BYTES, MAX_RATIO = 100_000, 20 * 1024**3, 250


def command():
    return str(Path(folder) / ("7z.exe" if os.name == "nt" else "7zz")) if folder else "7z"


def seven(job, arguments, password=None, cwd=None, output=None, timeout=3600):
    """Run 7-Zip. The password goes through its input, never its arguments."""
    process = subprocess.Popen([command(), arguments[0], "-sccUTF-8", "-bd", "-y", *arguments[1:]], cwd=cwd, stdin=subprocess.PIPE,
                               stdout=output or subprocess.PIPE, stderr=subprocess.STDOUT if output is None else subprocess.PIPE,
                               **({"creationflags": 0x08000000} if os.name == "nt" else {}))
    secret = ((password or "") + "\n").encode("utf-8") * 2
    import threading
    box = {}
    reader = threading.Thread(target=lambda: box.update(zip(("out", "err"), process.communicate(secret))), daemon=True)
    reader.start()
    started = time.monotonic()
    while reader.is_alive():
        reader.join(0.1)
        waited = time.monotonic() - started
        if job.stopped or waited > timeout:
            process.kill()
            reader.join()
            job.check()
            raise ToolError("The archive took too long.", "استغرقت معالجة الأرشيف وقتًا طويلًا.")
        job.step(min(0.95, waited / (waited + 8)))
    text = (box.get("out") or b"").decode("utf-8", "replace") + (box.get("err") or b"").decode("utf-8", "replace") if output is None else (box.get("err") or b"").decode("utf-8", "replace")
    if process.returncode not in (0, 1):
        if re.search(r"Wrong password|Enter password|encrypted archive", text, re.I):
            raise ToolError("This archive is locked. Write the correct password." if not password else "The password is not correct.",
                            "الأرشيف مقفول. اكتب كلمة السر الصحيحة." if not password else "كلمة السر غير صحيحة.")
        raise ToolError("The archive is damaged or its type is not supported.", "الأرشيف تالف أو نوعه غير مدعوم.")
    return text


def entries(job, source, password=None):
    """The table of contents, without extracting."""
    text = seven(job, ["l", "-slt", "--", str(source)], password, timeout=120)
    head, _, body = text.partition("----------")
    found = []
    for part in re.split(r"\r?\n\r?\n", body):
        item = dict(line.split(" = ", 1) if " = " in line else (line.removesuffix(" ="), "") for line in part.splitlines() if " =" in line)
        if "Path" not in item:
            continue
        attributes = item.get("Attributes", "")
        is_folder = item.get("Folder") == "+" or attributes.startswith("D")
        link = bool(item.get("Symbolic Link") or item.get("Hard Link")) or bool(re.search(r"(^| )l[rwx-]{9}", attributes))
        found.append(dict(name=item["Path"].replace("\\", "/"), size=int(item.get("Size") or 0), packed=int(item.get("Packed Size") or 0),
                          folder=is_folder, link=link, locked=item.get("Encrypted") == "+", date=item.get("Modified", "")[:16]))
        if len(found) > MAX_ENTRIES:
            raise ToolError("The archive holds too many files.", "الأرشيف يحتوي على عدد ملفات كبير جدًا.")
    kind = re.search(r"^Type = (\S+)", head, re.M)
    if len(found) == 1 and not found[0]["name"]:
        found[0]["name"] = source.stem
    return found, kind[1].lower() if kind else ""


def unsafe(name):
    parts = PurePosixPath(name).parts
    return (not parts or name.startswith("/") or ".." in parts or re.match(r"^[A-Za-z]:", name) or "\0" in name
            or any(RESERVED.match(p) or p.endswith((" ", ".")) or re.search(r'[<>:"|?*\x01-\x1f]', p) for p in parts))


def verified(job, source, password, names=None):
    found, kind = entries(job, source, password)
    chosen = [e for e in found if names is None or e["name"] in names or any(e["name"].startswith(n.rstrip("/") + "/") for n in names)]
    if names is not None and not chosen:
        raise ToolError("This file is not in the archive.", "الملف غير موجود في الأرشيف.")
    bad = next((e["name"] for e in chosen if unsafe(e["name"])), None)
    if bad:
        raise ToolError(f"Refused: the archive has an unsafe name ({bad[:80]}).", f"تم الرفض: الأرشيف به اسم غير آمن ({bad[:80]}).")
    if any(e["link"] for e in chosen):
        raise ToolError("Refused: the archive contains links to other places.", "تم الرفض: الأرشيف به روابط إلى أماكن أخرى.")
    total = sum(e["size"] for e in chosen)
    if total > MAX_BYTES or total > max(source.stat().st_size, 1) * MAX_RATIO + 200 * 1024**2:
        raise ToolError("Refused: the archive expands to an unsafe size.", "تم الرفض: حجم الأرشيف بعد فكه غير آمن.")
    folded = [e["name"].casefold().rstrip("/") for e in chosen]
    if len(set(folded)) != len(folded):
        raise ToolError("Refused: two files in the archive have the same name on Windows.", "تم الرفض: في الأرشيف ملفان بنفس الاسم على ويندوز.")
    return chosen, kind, total


def unpack(job, source, target, password=None, names=None):
    chosen, kind, total = verified(job, source, password, names)
    free = shutil.disk_usage(target).free
    if total > free - 64 * 1024**2:
        raise ToolError("There is not enough free disk space.", "مساحة القرص الحرة لا تكفي.")
    inner = [f"-i!{e['name']}" for e in chosen if not e["folder"]] if names is not None else []
    if len(inner) > 200:
        listing = Path(target) / ".names"
        listing.write_text("\n".join(e["name"] for e in chosen if not e["folder"]), encoding="utf-8")
        inner = [f"-i@{listing}"]
    seven(job, ["x", "-snl-", f"-o{target}", *inner, "--", str(source)], password)
    (Path(target) / ".names").unlink(missing_ok=True)
    root, written, note = Path(target).resolve(), 0, web_mark(source)
    for item in Path(target).rglob("*"):
        info = item.lstat()
        if item.is_symlink() or getattr(info, "st_file_attributes", 0) & 0x400 or root not in item.resolve().parents:
            raise ToolError("Refused: the archive tried to write outside its folder.", "تم الرفض: حاول الأرشيف الكتابة خارج مجلده.")
        if item.is_file():
            written += info.st_size
            mark_web(item, note)
    if written > total + 1024**2:
        raise ToolError("Refused: the archive lied about its size.", "تم الرفض: حجم الأرشيف الحقيقي مختلف عن المعلن.")
    if kind in ("gzip", "bzip2", "xz") and len(chosen) == 1:
        files = [f for f in Path(target).iterdir() if f.is_file()]
        if len(files) == 1 and files[0].suffix.lower() == ".tar":
            nested = files[0]
            hold = Path(target) / ("." + uuid.uuid4().hex)
            hold.mkdir()
            unpack(job, nested, hold)
            nested.unlink()
            for child in hold.iterdir():
                child.rename(Path(target) / child.name)
            hold.rmdir()


PASSWORD = param("password", "password", "Password (if locked)", "كلمة السر (لو الأرشيف مقفول)", "")
LEVEL = param("level", "choice", "Compression", "قوة الضغط", "5", choices=[["1", "Fast", "سريع"], ["5", "Normal", "عادي"], ["9", "Smallest", "أصغر حجم"], ["0", "None", "بدون ضغط"]])


@op("archive.extract", "Extract an archive", "فك ضغط أرشيف", "ZIP, 7Z, RAR, TAR and GZ into a new folder", "يفك ZIP و7Z وRAR وTAR وGZ في مجلد جديد",
    ARCHIVES, "", [PASSWORD], mode="folder", suffix="extracted", secret=True)
def extract(job, source, target, p):
    unpack(job, source, target, p["password"])


@op("archive.create", "Compress files", "ضغط ملفات", "Put files in one ZIP, 7Z or TAR.GZ", "جمع الملفات في ZIP أو 7Z أو TAR.GZ",
    ("*",), "param", [param("format", "choice", "Type", "النوع", "zip", choices=[["zip", "ZIP (opens everywhere)", "ZIP (يفتح في أي مكان)"], ["7z", "7Z (smallest)", "7Z (أصغر حجم)"], ["tar.gz", "TAR.GZ", "TAR.GZ"], ["tar", "TAR", "TAR"]]), LEVEL,
                      param("password", "password", "Password (optional, ZIP and 7Z)", "كلمة سر (اختيارية، لـZIP و7Z)", ""),
                      param("names", "bool", "Hide file names too (7Z)", "إخفاء أسماء الملفات أيضًا (7Z)", False, advanced=True)], mode="join", suffix="archive", secret=True)
def create(job, sources, target, p):
    make(job, sources, target, p["format"], p["level"], p["password"], p["names"])


def make(job, sources, target, kind, level="5", password="", hide=False):
    if password and kind.startswith("tar"):
        raise ToolError("TAR has no password. Choose ZIP or 7Z.", "صيغة TAR لا تدعم كلمة السر. اختر ZIP أو 7Z.")
    if password and kind == "zip" and not password.isascii():
        raise ToolError("ZIP passwords must use English letters, digits and symbols. 7Z accepts Arabic.", "كلمة سر ZIP يجب أن تكون بحروف إنجليزية وأرقام ورموز. صيغة 7Z تقبل العربية.")
    if any(c in password for c in "\r\n"):
        raise ToolError("The password must be one line.", "كلمة السر يجب أن تكون في سطر واحد.")
    names = [Path(s).name.casefold() for s in sources]
    if len(set(names)) != len(names):
        raise ToolError("Two files have the same name. Rename one first.", "يوجد ملفان بنفس الاسم. غيّر اسم أحدهما أولًا.")
    target = Path(target)
    if kind == "tar.gz":
        inner = target.with_name(target.name + ".tar")
        try:
            seven(job, ["a", "-ttar", str(inner), "--", *map(str, sources)])
            seven(job, ["a", "-tgzip", f"-mx{level or 5}", str(target), "--", str(inner)])
        finally:
            inner.unlink(missing_ok=True)
    else:
        extra = []
        if password:
            extra = ["-p"] + (["-mem=AES256"] if kind == "zip" else ["-mhe=on"] if hide else [])
        if kind == "zip":
            extra.append("-mcu=on")
        seven(job, ["a", f"-t{kind}", *([] if kind == "tar" else [f"-mx{level}"]), *extra, str(target), "--", *map(str, sources)], password or None)
    check = seven(job, ["t", f"-t{'gzip' if kind == 'tar.gz' else kind}", "--", str(target)], password or None)
    if "Everything is Ok" not in check:
        raise ToolError("The new archive did not pass its check.", "لم ينجح فحص الأرشيف الجديد.")


@op("archive.test", "Check an archive", "فحص سلامة أرشيف", "Reads every file inside and reports damage", "يقرأ كل الملفات بالداخل ويبلغ عن أي تلف",
    ARCHIVES, "", [PASSWORD], mode="report", secret=True)
def test(job, sources, p):
    rows = []
    for source in sources:
        try:
            found, _ = entries(job, source, p["password"])
            seven(job, ["t", "--", str(source)], p["password"])
            count = sum(not e["folder"] for e in found)
            rows.append(dict(level="good", en=f"{source.name}: {count} files, no damage.", ar=f"{source.name}: {count} ملف، بدون تلف."))
        except ToolError as error:
            rows.append(dict(level="bad", en=f"{source.name}: {error.en}", ar=f"{source.name}: {error.ar}"))
    return dict(rows=rows)


# The archive window ----------------------------------------------------

@api("archive.list")
def listing(job, path, password="", **unused_):
    source = regular_file(path)
    found, kind = entries(job, source, password)
    return dict(items=found[:20000], total=len(found), kind=kind, writable=kind in ("zip", "7z", "tar"))


@api("archive.take")
def take(job, path, names, target, password="", **unused_):
    """Extract chosen entries into a new folder beside the target name."""
    source = regular_file(path)
    result = unused(Path(target), source.stem, "")
    with Staged(result, True) as stage:
        unpack(job, source, stage, password, list(names) if names else None)
    return dict(path=str(result))


@api("archive.peek")
def peek(job, path, name, session, password="", **unused_):
    """Stage exactly one entry for opening in a workspace tab."""
    source = regular_file(path)
    hold = Path(session) / uuid.uuid4().hex
    hold.mkdir()
    unpack(job, source, hold, password, [name])
    file = hold.joinpath(*PurePosixPath(name).parts)
    if not file.is_file():
        files = [f for f in hold.rglob("*") if f.is_file()]
        if len(files) != 1:
            raise ToolError("This file could not be read from the archive.", "تعذرت قراءة الملف من الأرشيف.")
        file = files[0]
    return dict(path=str(file))


@api("archive.change")
def change(job, path, action, names=(), files=(), new_name="", password="", **unused_):
    """Add, delete or rename in a verified copy, then replace the archive and
    keep the earlier one beside it."""
    source = regular_file(path)
    stage = source.parent / (".modocs-" + uuid.uuid4().hex + source.suffix)
    lock = ["-p"] if password else []
    try:
        shutil.copyfile(source, stage)
        if action == "add":
            seven(job, ["a", *lock, str(stage), "--", *[str(regular_file(f)) for f in files]], password)
        elif action == "delete":
            seven(job, ["d", *lock, str(stage), "--", *names], password)
        elif action == "rename":
            if unsafe(new_name):
                raise ToolError("Choose a normal file name.", "اختر اسم ملف عاديًا.")
            seven(job, ["rn", *lock, str(stage), "--", names[0], new_name], password)
        else:
            raise ToolError("Unknown change.", "تغيير غير معروف.")
        found, _ = entries(job, stage, password)
        if found:
            seven(job, ["t", "--", str(stage)], password)
        backup = unused(source.parent, source.stem + ".previous", source.suffix)
        move_new(source, backup)
        try:
            move_new(stage, source)
        except OSError:
            move_new(backup, source)
            raise
        return dict(backup=str(backup))
    finally:
        stage.unlink(missing_ok=True)
