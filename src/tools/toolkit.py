"""Tool registry, job control and create-only publication shared by every local tool.

A tool declares its bilingual name, the files it accepts and its options once.
The Windows workspace, Mo Batch and Mo Automation are all built from that
declaration, so a tool never appears in one place with different rules.
"""
import contextlib
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
import time
import uuid

MAX_INPUT = 2 * 1024**3
OPS = {}
APIS = {}
ORDER = ["pdf", "convert", "image", "scan", "archive", "protect", "file"]
CATEGORIES = {
    "pdf": ("PDF", "أدوات PDF"),
    "convert": ("Convert", "تحويل الملفات"),
    "image": ("Images", "الصور"),
    "scan": ("Scan and OCR", "المسح والتعرف على النص"),
    "archive": ("Archives", "الأرشيف والضغط"),
    "protect": ("Privacy and protection", "الخصوصية والحماية"),
    "file": ("Files and recovery", "الملفات والإنقاذ"),
}


class ToolError(Exception):
    """A failure the person can act on, in both interface languages."""

    def __init__(self, en, ar):
        super().__init__(en)
        self.en, self.ar = en, ar


class Cancelled(Exception):
    pass


class Job:
    """Progress and cooperative cancellation for one running operation."""

    def __init__(self):
        self.fraction, self.note, self.stopped = 0.0, "", False
        self.base, self.span = 0.0, 1.0

    def step(self, fraction, note=None):
        if self.stopped:
            raise Cancelled()
        self.fraction = self.base + self.span * max(0.0, min(1.0, fraction))
        if note is not None:
            self.note = note

    def check(self):
        if self.stopped:
            raise Cancelled()

    def part(self, index, count):
        self.base, self.span = index / count, 1 / count


def param(name, kind, en, ar, default=None, **more):
    return dict(name=name, type=kind, en=en, ar=ar, default=default, **more)


def op(key, en, ar, hint_en, hint_ar, inputs, output, params=(), mode="each", suffix=None, secret=False):
    """mode: each = one output per input, join = many inputs to one output,
    folder = one input to a folder of outputs, report = findings only."""
    category = key.split(".")[0]

    def register(function):
        OPS[key] = dict(key=key, category=category, en=en, ar=ar, hint_en=hint_en, hint_ar=hint_ar,
                        inputs=list(inputs), output=output, params=list(params), mode=mode,
                        suffix=suffix or key.split(".")[1], secret=secret, run=function)
        return function
    return register


def api(name):
    def register(function):
        APIS[name] = function
        return function
    return register


def manifest():
    tools = [{k: v for k, v in item.items() if k not in ("run", "ahead")} for item in OPS.values()]
    tools.sort(key=lambda t: ORDER.index(t["category"]))
    return dict(categories=[dict(key=k, en=CATEGORIES[k][0], ar=CATEGORIES[k][1]) for k in ORDER], tools=tools)


def regular_file(value, extensions=None, limit=MAX_INPUT):
    path = Path(value)
    if not path.is_absolute():
        raise ToolError("Choose a file on this PC.", "اختر ملفًا على هذا الجهاز.")
    try:
        info = path.lstat()
    except OSError:
        raise ToolError(f"The file is not available: {path.name}", f"الملف غير متاح: {path.name}") from None
    if not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise ToolError(f"Not a regular file: {path.name}", f"ليس ملفًا عاديًا: {path.name}")
    if extensions and "*" not in extensions and path.suffix.lower() not in extensions:
        raise ToolError(f"This tool does not accept {path.name}.", f"هذه الأداة لا تقبل الملف {path.name}.")
    if info.st_size > limit:
        raise ToolError(f"The file is too large: {path.name}", f"الملف كبير جدًا: {path.name}")
    return path


def web_mark(path):
    """The Windows note that a file came from another computer, or None."""
    if os.name != "nt":
        return None
    try:
        with open(f"{path}:Zone.Identifier", "rb") as stream:
            return stream.read(65536)
    except OSError:
        return None


def mark_web(path, note=b"[ZoneTransfer]\r\nZoneId=3\r\n"):
    """Keep Windows' own warnings for programs that came from elsewhere."""
    if os.name == "nt" and note:
        try:
            with open(f"{path}:Zone.Identifier", "wb") as stream:
                stream.write(note)
        except OSError:
            pass  # FAT and network folders have no such note.


RESERVED = re.compile(r"^(con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])(\..*)?$", re.I)


def safe_name(name, fallback="file"):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f\u202a-\u202e\u2066-\u2069]', "_", name).strip().rstrip(". ")
    name = name[:180].rstrip(". ")
    if not name or name in (".", ".."):
        name = fallback
    return "_" + name if RESERVED.match(name) else name


def unused(folder, stem, extension, taken=()):
    """First free name. Comparisons ignore case because Windows does."""
    taken = {str(t).casefold() for t in taken}
    stem = safe_name(stem)
    for number in range(1, 10000):
        path = Path(folder) / (stem + (f" ({number})" if number > 1 else "") + extension)
        if not os.path.lexists(path) and str(path).casefold() not in taken:
            return path
    raise ToolError("Too many files share this name.", "يوجد عدد كبير من الملفات بنفس الاسم.")


def move_new(source, target):
    """Publish without ever replacing an existing file."""
    if os.name == "nt":
        os.rename(source, target)  # Windows refuses an existing target.
    else:
        if Path(source).is_dir():
            if os.path.lexists(target):
                raise FileExistsError(target)
            os.rename(source, target)
            return
        os.link(source, target)
        os.unlink(source)


class Staged:
    """A private sibling path that becomes the result only when complete."""

    def __init__(self, target, folder=False):
        self.target = Path(target)
        self.path = self.target.parent / (".modocs-" + uuid.uuid4().hex + ("" if folder else self.target.suffix))
        self.folder = folder

    def __enter__(self):
        self.target.parent.mkdir(parents=True, exist_ok=True)
        if self.folder:
            self.path.mkdir()
        return self.path

    def __exit__(self, kind, value, trace):
        try:
            if kind is None:
                if not self.folder:
                    with open(self.path, "r+b") as output:
                        os.fsync(output.fileno())
                move_new(self.path, self.target)
        finally:
            if self.folder:
                shutil.rmtree(self.path, ignore_errors=True)
            else:
                self.path.unlink(missing_ok=True)


def options(tool, given):
    """Validate options against the declaration and fill in defaults."""
    given = dict(given or {})
    values = {}
    for item in tool["params"]:
        name, kind = item["name"], item["type"]
        value = given.pop(name, None)
        if value is None or (value == "" and kind != "text"):
            value = item["default"]
        if kind == "int" and value is not None:
            try:
                value = int(str(value).translate(DIGITS))
            except ValueError:
                raise ToolError(f"Enter a number for “{item['en']}”.", f"اكتب رقمًا في «{item['ar']}».") from None
            low, high = item.get("min", -10**9), item.get("max", 10**9)
            if not low <= value <= high:
                raise ToolError(f"“{item['en']}” must be from {low} to {high}.", f"«{item['ar']}» من {low} إلى {high}.")
        elif kind == "bool":
            value = value in (True, "true", "True", 1)
        elif kind == "choice" and value not in [c[0] for c in item["choices"]]:
            raise ToolError(f"Choose a value for “{item['en']}”.", f"اختر قيمة لـ«{item['ar']}».")
        if item.get("required") and not value:
            raise ToolError(f"Fill in “{item['en']}”.", f"أكمل خانة «{item['ar']}».")
        values[name] = value
    if given:
        raise ToolError("Unknown option: " + ", ".join(given), "خيار غير معروف: " + ", ".join(given))
    return values


DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def page_list(text, count, empty_is_all=True):
    """Parse “1-3, 7, 10-” into zero-based pages, in the order written.
    Arabic digits and the Arabic comma work too."""
    text = (text or "").translate(DIGITS).replace("،", ",").replace("–", "-").strip()
    if not text:
        return list(range(count)) if empty_is_all else []
    pages = []
    for item in re.split(r"[,\s]+(?!-)", text):
        if not item:
            continue
        match = re.fullmatch(r"(\d*)\s*(-?)\s*(\d*)", item)
        if not match or not (match[1] or match[3]):
            raise bad_pages(count)
        first = int(match[1] or 1)
        last = int(match[3] or count) if match[2] else first
        if not (1 <= first <= count and 1 <= last <= count):
            raise bad_pages(count)
        pages.extend(range(first - 1, last) if first <= last else range(first - 1, last - 2, -1))
    if not pages:
        raise bad_pages(count)
    return pages


def bad_pages(count):
    return ToolError(f"Write pages like 1-3, 7. This file has {count} pages.",
                     f"اكتب الصفحات بهذا الشكل: ‎1-3, 7‎. عدد صفحات الملف {count}.")


def output_extension(tool, values, source):
    extension = tool["output"]
    if extension == "same":
        return source.suffix.lower()
    if extension == "param":
        return "." + values["format"]
    return extension


def plan(key, inputs, folder, given):
    """What would be created, without creating anything."""
    tool = OPS.get(key)
    if tool is None:
        raise ToolError("Unknown tool.", "أداة غير معروفة.")
    values = options(tool, given)
    if not inputs and tool["inputs"]:
        raise ToolError("Add at least one file.", "أضف ملفًا واحدًا على الأقل.")
    sources = [regular_file(i, tool["inputs"]) for i in inputs]
    if tool["mode"] == "report":
        return dict(tool=tool, values=values, sources=sources, results=[])
    if not sources:  # Tools that take a folder option instead of files.
        folder = Path(folder) if folder else Path(values["folder"]).parent
        stem = Path(values["folder"]).name + time.strftime(" %Y-%m-%d")
        return dict(tool=tool, values=values, sources=[], results=[unused(folder, stem + " - " + tool["suffix"], tool["output"])])
    folder = Path(folder) if folder else sources[0].parent
    taken, results = [], []
    for source in sources[:1] if tool["mode"] == "join" else sources:
        extension = "" if tool["mode"] == "folder" else output_extension(tool, values, source)
        results.append(unused(folder, source.stem + " - " + tool["suffix"], extension, taken))
        taken.append(results[-1])
    return dict(tool=tool, values=values, sources=sources, results=results)


def run(key, inputs, folder, given, job=None, on_error="stop"):
    """Run a tool. Originals are only ever read. Returns one record per result."""
    job = job or Job()
    todo = plan(key, inputs, folder, given)
    tool, values, sources = todo["tool"], todo["values"], todo["sources"]
    if tool["mode"] == "report":
        return [dict(source=str(sources[0]) if sources else "", output="", report=tool["run"](job, sources, values), ok=True)]
    if tool["mode"] == "join":
        with Staged(todo["results"][0]) as stage:
            note = tool["run"](job, sources, stage, values)
        return [dict(source=str(sources[0]) if sources else "", output=str(todo["results"][0]), ok=True, note=note)]
    records, pairs = [], list(zip(sources, todo["results"]))
    for first in range(0, len(pairs), 12):
        group = pairs[first:first + 12]
        with together(key, job, [source for source, _ in group], values):
            for index, (source, result) in enumerate(group, first):
                job.part(index, len(sources))
                job.step(0, source.name)
                try:
                    with Staged(result, tool["mode"] == "folder") as stage:
                        note = tool["run"](job, source, stage, values)
                    records.append(dict(source=str(source), output=str(result), ok=True, note=note))
                except Cancelled:
                    raise
                except Exception as error:
                    if on_error == "stop" and len(sources) == 1:
                        raise
                    en, ar = describe(error)
                    records.append(dict(source=str(source), output="", ok=False, en=en, ar=ar))
                    if on_error == "stop":
                        return records
    return records


def together(key, job, sources, values):
    """Some tools do a group of files much faster than one by one."""
    prepare = OPS[key].get("ahead")
    return prepare(job, sources, values) if prepare and len(sources) > 1 else contextlib.nullcontext()


def describe(error):
    if isinstance(error, ToolError):
        return error.en, error.ar
    if isinstance(error, FileExistsError):
        return "A file with this name already exists.", "يوجد ملف بنفس الاسم."
    if isinstance(error, PermissionError):
        return "Windows denied access to this file or folder.", "منع ويندوز الوصول إلى هذا الملف أو المجلد."
    if isinstance(error, OSError) and error.errno == 28:
        return "The disk is full.", "القرص ممتلئ."
    if isinstance(error, MemoryError):
        return "There is not enough free memory.", "الذاكرة المتاحة لا تكفي."
    return "This file could not be read. It may be damaged, or not the type its name says.", \
           "تعذرت قراءة هذا الملف. قد يكون تالفًا أو نوعه مختلفًا عن اسمه."


def open_picture(source):
    """Only the picture types MoDocs offers, whatever the file calls itself."""
    from PIL import Image
    return Image.open(source, formats=("PNG", "JPEG", "WEBP", "TIFF", "BMP", "DIB", "GIF"))


def bounded_zip(source, members=20000, total=1024**3):
    """Open a ZIP package only when its declared sizes are sane."""
    import zipfile
    try:
        archive = zipfile.ZipFile(source)
    except zipfile.BadZipFile:
        raise ToolError(f"{Path(source).name} is damaged. Try “Rescue a damaged file”.",
                        f"الملف {Path(source).name} تالف. جرّب أداة «إنقاذ ملف تالف».") from None
    items = archive.infolist()
    if len(items) > members or sum(i.file_size for i in items) > total:
        archive.close()
        raise ToolError("The file expands to an unsafe size.", "حجم الملف بعد فك الضغط غير آمن.")
    return archive


def scratch():
    return tempfile.TemporaryDirectory(prefix="modocs-tool-")


def resource(*parts):
    return Path(__file__).resolve().parent.joinpath(*parts)
