"""Mo Automation: saved recipes of verified tools, run locally and in order.

A recipe is a list of steps. A step names a registered tool and its options,
or an if/else over simple facts about the file. There is no scripting. The
assistant is a fixed bilingual phrase list, not an AI.
"""
import contextlib
import json
import os
from pathlib import Path
import re
import shutil
import threading
import time
import uuid

import toolkit
from toolkit import DIGITS, Job, OPS, ToolError, api, describe, move_new, regular_file, scratch, unused

FACTS = {"type": ("File type", "نوع الملف"), "size": ("Size in MB", "الحجم بالميغابايت"), "name": ("Name contains", "الاسم يحتوي على")}


def store(name="Recipes"):
    from tool_vault import root
    folder = root / name
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def check(recipe):
    """Reject anything outside the declared tools and options."""
    if not isinstance(recipe.get("steps"), list) or not recipe["steps"]:
        raise ToolError("Add at least one step.", "أضف خطوة واحدة على الأقل.")

    def walk(steps, depth):
        if depth > 4 or len(steps) > 40:
            raise ToolError("The recipe is too long.", "الوصفة طويلة جدًا.")
        for step in steps:
            if "if" in step:
                rule = step["if"]
                if rule.get("fact") not in FACTS or rule.get("is") not in ("equals", "over", "under", "contains"):
                    raise ToolError("A condition is not complete.", "يوجد شرط غير مكتمل.")
                walk(step.get("then", []), depth + 1)
                walk(step.get("else", []), depth + 1)
                continue
            tool = OPS.get(step.get("op"))
            if not tool or tool["mode"] == "report" or not tool["inputs"]:
                raise ToolError("A step uses an unknown tool.", "توجد خطوة تستخدم أداة غير معروفة.")
            if not tool["secret"]:
                toolkit.options(tool, step.get("params"))
    walk(recipe["steps"], 0)


def true(rule, path):
    fact, value = rule["fact"], str(rule.get("value", "")).translate(DIGITS).strip()
    if fact == "type":
        return path.suffix.lower().lstrip(".") in [v.strip().lstrip(".").lower() for v in re.split(r"[,،\s]+", value)]
    if fact == "size":
        limit = float(value or 0) * 1024**2
        return path.stat().st_size > limit if rule["is"] == "over" else path.stat().st_size < limit
    return value.casefold() in path.name.casefold()


def flow(job, steps, files, folder, secrets, trail):
    """Run the steps over the files. Join tools collapse the list to one."""
    for number, step in enumerate(steps):
        job.check()
        if "if" in step:
            yes = [f for f in files if true(step["if"], f)]
            no = [f for f in files if f not in yes]
            files = flow(job, step.get("then", []), yes, folder, secrets, trail) + flow(job, step.get("else", []), no, folder, secrets, trail)
            continue
        if not files:
            return []
        tool = OPS[step["op"]]
        accepted = [f for f in files if "*" in tool["inputs"] or f.suffix.lower() in tool["inputs"]]
        passed = [f for f in files if f not in accepted]
        if not accepted:
            raise ToolError(f"“{tool['en']}” cannot use {files[0].name}.", f"أداة «{tool['ar']}» لا تقبل {files[0].name}.")
        place = Path(folder) / uuid.uuid4().hex
        place.mkdir()
        params = dict(step.get("params") or {}, **secrets.get(step["op"], {}))
        for item in tool["params"]:
            if item["name"] == "repeat" and "password" in params:
                params["repeat"] = params["password"]
        results = []
        for record in toolkit.run(step["op"], [str(f) for f in accepted], str(place), params, Inner(job)):
            if not record["ok"]:
                raise ToolError(record["en"], record["ar"])
            made = Path(record["output"])
            if made.is_dir():
                results += sorted(p for p in made.rglob("*") if p.is_file())
            else:
                # Keep the first name through the chain instead of growing it.
                clean = made.with_name(re.sub(r" - " + re.escape(tool["suffix"]) + r"(?= \(\d+\)|$)", "", made.stem) + made.suffix)
                if clean != made and not clean.exists():
                    made.rename(clean)
                    made = clean
                results.append(made)
        trail.append(step["op"])
        files = results + passed
    return files


class Inner(Job):
    """Steps report through the outer job without moving its bar."""

    def __init__(self, outer):
        super().__init__()
        self.outer = outer

    def step(self, fraction, note=None):
        self.outer.check()

    def check(self):
        self.outer.check()


class Run:
    def __init__(self, recipe, files, output, secrets=None, mode="skip", retries=1, ident=None):
        check(recipe)
        self.id = ident or uuid.uuid4().hex
        self.recipe, self.output, self.secrets = recipe, Path(output), secrets or {}
        self.mode, self.retries = mode, max(0, min(3, int(retries)))
        self.files = [str(regular_file(f)) for f in files]
        self.rows = [dict(file=f, state="waiting", outputs=[], en="", ar="") for f in self.files]
        self.paused, self.job, self.state = threading.Event(), Job(), "waiting"
        self.together = joins(recipe["steps"])
        self.started = time.time()
        self.finished = None

    def journal(self):
        return store("Runs") / f"{self.id}.json"

    def save(self):
        if any(OPS[s["op"]]["secret"] for s in flat(self.recipe["steps"])) and self.secrets:
            secret = True
        else:
            secret = False
        data = dict(id=self.id, recipe=self.recipe, output=str(self.output), mode=self.mode, retries=self.retries, rows=self.rows, state=self.state, started=self.started, finished=self.finished, needs_password=secret)
        stage = self.journal().with_suffix(".new")
        stage.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        os.replace(stage, self.journal())

    def work(self, job):
        self.job, self.state = job, "running"
        self.output.mkdir(parents=True, exist_ok=True)
        groups = [self.rows] if self.together else [[row] for row in self.rows]
        first, group_ready = self.recipe["steps"][0], None
        try:
            for index, group in enumerate(groups):
                if index % 12 == 0:
                    if group_ready:
                        group_ready.__exit__(None, None, None)
                    group_ready = self.ahead(job, first, groups[index:index + 12])
                    group_ready.__enter__()
                while self.paused.is_set():
                    self.state = "paused"
                    job.check()
                    time.sleep(0.1)
                self.state = "running"
                if all(r["state"] == "done" for r in group):
                    continue
                job.step(index / len(groups), Path(group[0]["file"]).name)
                self.one(job, group)
                if index % 20 == 0 or index == len(groups) - 1:
                    self.save()
                if group[0]["state"] == "failed" and self.mode == "stop":
                    break
            self.state = "done" if all(r["state"] == "done" for r in self.rows) else "partly"
        except toolkit.Cancelled:
            self.state = "cancelled"
            raise
        finally:
            if group_ready:
                group_ready.__exit__(None, None, None)
            self.finished = time.time()
            self.save()
        return self.report()

    def ahead(self, job, step, groups):
        """Let the first step prepare the next files together when it can."""
        files = [Path(row["file"]) for group in groups for row in group if row["state"] != "done"]
        tool = OPS.get(step.get("op", ""), {})
        files = [f for f in files if f.is_file() and f.suffix.lower() in tool.get("inputs", ())]
        if self.together or not tool.get("ahead") or not files:
            return contextlib.nullcontext()
        return toolkit.together(step["op"], Inner(job), files, toolkit.options(tool, dict(step.get("params") or {})))

    def one(self, job, group):
        for attempt in range(self.retries + 1):
            job.check()
            try:
                with scratch() as folder:
                    made = flow(job, self.recipe["steps"], [regular_file(r["file"]) for r in group], folder, self.secrets, [])
                    outputs = []
                    for file in made:
                        target = unused(self.output, file.stem, file.suffix)
                        stage = target.with_name(".modocs-" + uuid.uuid4().hex)
                        try:
                            shutil.copyfile(file, stage)
                            move_new(stage, target)
                        finally:
                            stage.unlink(missing_ok=True)
                        outputs.append(str(target))
                for row in group:
                    row.update(state="done", outputs=outputs, en="", ar="")
                return
            except toolkit.Cancelled:
                raise
            except Exception as error:
                en, ar = describe(error)
                for row in group:
                    row.update(state="failed", en=en, ar=ar)
                if isinstance(error, ToolError):
                    return  # The same input would fail the same way.
                time.sleep(0.3 * (attempt + 1))

    def report(self):
        done = sum(r["state"] == "done" for r in self.rows)
        return dict(id=self.id, state=self.state, done=done, total=len(self.rows), rows=self.rows[:5000], output=str(self.output), seconds=round((self.finished or time.time()) - self.started, 1))


def flat(steps):
    for step in steps:
        if "if" in step:
            yield from flat(step.get("then", []))
            yield from flat(step.get("else", []))
        else:
            yield step


def joins(steps):
    return any(OPS[s["op"]]["mode"] == "join" for s in flat(steps))


runs = {}


@api("auto.recipes")
def recipes(job, **unused_):
    items = []
    for file in store().glob("*.json"):
        try:
            items.append(json.loads(file.read_text(encoding="utf-8")))
        except ValueError:
            continue
    return dict(items=sorted(items, key=lambda r: (not r.get("favorite"), r["name"].casefold())), ready=READY)


@api("auto.save")
def save(job, recipe, **unused_):
    check(recipe)
    if not str(recipe.get("name", "")).strip():
        raise ToolError("Give the recipe a name.", "اكتب اسمًا للوصفة.")
    recipe = {k: recipe[k] for k in ("id", "name", "steps", "favorite", "output", "watch", "schedule") if k in recipe}
    if not re.fullmatch(r"[0-9a-f]{32}", recipe.get("id") or ""):
        recipe["id"] = uuid.uuid4().hex
    for step in flat(recipe["steps"]):  # Passwords are asked for on every run.
        for item in OPS[step["op"]]["params"]:
            if item["type"] == "password":
                step.get("params", {}).pop(item["name"], None)
    file = store() / (recipe["id"] + ".json")
    stage = file.with_suffix(".new")
    stage.write_text(json.dumps(recipe, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(stage, file)
    return dict(recipe=recipe)


@api("auto.delete")
def delete(job, id, **unused_):
    if re.fullmatch(r"[0-9a-f]{32}", id):
        (store() / (id + ".json")).unlink(missing_ok=True)
    return recipes(job)


@api("auto.preview")
def preview(job, recipe, files, output, **unused_):
    """What each file would go through. Nothing is written."""
    check(recipe)
    rows, sources = [], [regular_file(f) for f in files]

    def names(steps, kinds, trail):
        for step in steps:
            if "if" in step:
                rule = step["if"]
                branch = "then" if rule["fact"] != "type" or any(true(rule, Path("x" + k)) if rule["fact"] == "type" else False for k in kinds) else "else"
                kinds = names(step.get(branch, []), kinds, trail)
                continue
            tool = OPS[step["op"]]
            bad = [k for k in kinds if "*" not in tool["inputs"] and k not in tool["inputs"]]
            if bad:
                raise ToolError(f"Step “{tool['en']}” cannot use {bad[0]} files.", f"الخطوة «{tool['ar']}» لا تقبل ملفات {bad[0]}.")
            trail.append(step["op"])
            if tool["output"] == "param":
                kinds = {"." + toolkit.options(tool, {k: v for k, v in (step.get("params") or {}).items()})["format"]}
            elif tool["output"] == "":
                kinds = {".pdf"} if step["op"] == "pdf.split" else {".png"} if step["op"] == "pdf.to_images" else {".*"}
            elif tool["output"] != "same":
                kinds = {tool["output"]}
        return kinds
    for source in sources:
        trail = []
        try:
            kinds = names(recipe["steps"], {source.suffix.lower()}, trail)
            rows.append(dict(file=str(source), steps=trail, result=source.stem + sorted(kinds)[0] if kinds else source.name, en="", ar=""))
        except ToolError as error:
            rows.append(dict(file=str(source), steps=trail, result="", en=error.en, ar=error.ar))
    free = shutil.disk_usage(Path(output) if Path(output).exists() else Path(output).anchor).free
    return dict(rows=rows, problems=sum(bool(r["en"]) for r in rows), together=joins(recipe["steps"]), size=sum(s.stat().st_size for s in sources), free=free)


@api("auto.run")
def run(job, recipe, files, output, secrets=None, mode="skip", retries=1, **unused_):
    item = Run(recipe, files, output, secrets, mode, retries)
    runs[item.id] = item
    return item.work(job)


@api("auto.pause")
def pause(job, on=True, **unused_):
    for item in runs.values():
        if item.state in ("running", "paused"):
            item.paused.set() if on else item.paused.clear()
    return {}


@api("auto.progress")
def progress(job, **unused_):
    active = next((r for r in runs.values() if r.state in ("running", "paused")), None)
    if not active:
        return dict(state="")
    return dict(state=active.state, done=sum(r["state"] == "done" for r in active.rows), failed=sum(r["state"] == "failed" for r in active.rows), total=len(active.rows))


@api("auto.history")
def history(job, **unused_):
    items = []
    for file in sorted(store("Runs").glob("*.json"), key=lambda f: -f.stat().st_mtime)[:50]:
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
        except ValueError:
            continue
        items.append(dict(id=data["id"], name=data["recipe"].get("name", ""), state="interrupted" if data["state"] in ("running", "paused") and data["id"] not in runs else data["state"],
                          done=sum(r["state"] == "done" for r in data["rows"]), total=len(data["rows"]), started=data["started"], output=data["output"], needs_password=data["needs_password"]))
    return dict(items=items)


@api("auto.resume")
def resume(job, id, secrets=None, **unused_):
    """Continue an interrupted or partly failed run. Finished files stay."""
    data = json.loads((store("Runs") / f"{Path(id).name}.json").read_text(encoding="utf-8"))
    item = Run(data["recipe"], [r["file"] for r in data["rows"]], data["output"], secrets, data["mode"], data["retries"], data["id"])
    item.rows = data["rows"]
    runs[item.id] = item
    return item.work(job)


@api("auto.report")
def report(job, id, target, arabic=False, **unused_):
    data = json.loads((store("Runs") / f"{Path(id).name}.json").read_text(encoding="utf-8"))
    words = dict(done="تم", failed="فشل", waiting="لم يبدأ") if arabic else dict(done="Done", failed="Failed", waiting="Not started")
    lines = [("تقرير MoDocs" if arabic else "MoDocs report") + " — " + data["recipe"].get("name", ""), time.strftime("%Y-%m-%d %H:%M", time.localtime(data["started"])), ""]
    for row in data["rows"]:
        lines.append(f"{words[row['state']]}\t{row['file']}" + (f"\t{row['ar' if arabic else 'en']}" if row["en"] else "\t" + " | ".join(row["outputs"])))
    with toolkit.Staged(Path(target)) as stage:
        stage.write_text("\n".join(lines) + "\n", encoding="utf-8-sig", newline="\r\n")
    return {}


# Watched folders -------------------------------------------------------

watchers = {}


class Watcher:
    """Runs a saved recipe on files that appear while MoDocs is open."""

    def __init__(self, recipe, folder, output, busy):
        self.recipe, self.folder, self.output, self.busy = recipe, Path(folder), Path(output), busy
        if self.output == self.folder:
            raise ToolError("Choose a different folder for the results.", "اختر مجلدًا مختلفًا للنتائج.")
        self.seen = {str(p): self.stamp(p) for p in self.files()}
        self.ready, self.done, self.failed, self.stopped = {}, 0, 0, threading.Event()
        threading.Thread(target=self.loop, daemon=True).start()

    def files(self):
        try:
            return [p for p in self.folder.iterdir() if p.is_file() and not p.is_symlink() and not p.name.startswith((".", "~$"))]
        except OSError:
            return []

    @staticmethod
    def stamp(path):
        try:
            info = path.stat()
            return info.st_mtime_ns, info.st_size
        except OSError:
            return None

    def loop(self):
        while not self.stopped.wait(3):
            for path in self.files():
                key, stamp = str(path), self.stamp(path)
                if stamp is None or self.seen.get(key) == stamp:
                    continue
                if self.ready.get(key) != stamp:  # Wait until the copy settles.
                    self.ready[key] = stamp
                    continue
                self.seen[key] = stamp
                self.ready.pop(key, None)
                try:
                    with self.busy:
                        item = Run(self.recipe, [key], self.output)
                        result = item.work(Job())
                    self.done += result["done"]
                    self.failed += result["total"] - result["done"]
                except Exception:
                    self.failed += 1


@api("auto.watch")
def watch(job, recipe=None, folder="", output="", busy=None, stop="", **unused_):
    if stop:
        item = watchers.pop(stop, None)
        if item:
            item.stopped.set()
    elif recipe:
        check(recipe)
        if any(OPS[s["op"]]["secret"] and any(p.get("required") for p in OPS[s["op"]]["params"]) for s in flat(recipe["steps"])):
            raise ToolError("A recipe that needs a password cannot run by itself.", "الوصفة التي تحتاج كلمة سر لا يمكن أن تعمل وحدها.")
        if not Path(folder).is_dir() or os.path.normcase(folder) == os.path.normcase(output) or not output:
            raise ToolError("Choose a folder to watch and a different folder for the results.", "اختر مجلدًا للمراقبة ومجلدًا مختلفًا للنتائج.")
        watchers[uuid.uuid4().hex] = Watcher(recipe, folder, output, busy or threading.Lock())
    return dict(items=[dict(id=k, name=w.recipe.get("name", ""), folder=str(w.folder), done=w.done, failed=w.failed) for k, w in watchers.items()])


# Ready recipes and the phrase assistant --------------------------------

READY = [
    dict(key="send", en="Word to a clean PDF, ready to send", ar="وورد إلى PDF نظيف جاهز للإرسال", steps=[dict(op="convert.office_pdf"), dict(op="protect.clean"), dict(op="pdf.compress")]),
    dict(key="contract", en="Convert, shrink and watermark", ar="تحويل وضغط وعلامة مائية", steps=[dict(op="convert.office_pdf"), dict(op="pdf.compress"), dict(op="pdf.watermark", params=dict(text="MoDocs"))]),
    dict(key="photos", en="Photos: resize, add a name, one ZIP", ar="الصور: تصغير وكتابة الاسم وملف ZIP واحد", steps=[dict(op="image.resize", params=dict(edge=1600)), dict(op="image.watermark", params=dict(text="© ")), dict(op="archive.create")]),
    dict(key="scans", en="Photos of papers to one searchable PDF", ar="صور الأوراق إلى PDF واحد قابل للبحث", steps=[dict(op="scan.clean"), dict(op="pdf.images_to_pdf"), dict(op="scan.searchable", params=dict(clean=False))]),
    dict(key="tmo", en="Word to a TMO document", ar="وورد إلى مستند TMO", steps=[dict(op="convert.to_tmo")]),
    dict(key="private", en="Remove hidden information", ar="حذف المعلومات المخفية", steps=[dict(op="protect.clean")]),
]

NUMBER = r"(\d+)"
PHRASES = [  # (pattern, tool, options from the match)
    (r"(to|into|as) (a )?searchable|searchable pdf|ocr|قابل للبحث|تعرف على النص", "scan.searchable", None),
    (r"(clean|fix|straighten).{0,20}(scan|page|paper)|(نظف|نضف|عدل|اضبط).{0,12}(المسح|الورق|الصفح)", "scan.clean", None),
    (r"(pdf|بي دي اف).{0,12}(to|into|إلى|الى|ل)\s*(word|docx|وورد|ورد)", "convert.pdf_word", None),
    (r"(pdf).{0,12}(to|into|إلى|الى|ل)\s*(excel|xlsx|إكسل|اكسل)", "convert.pdf_excel", None),
    (r"(pdf).{0,12}(to|into|إلى|الى|ل)\s*(images?|pictures?|png|jpe?g|صور)", "pdf.to_images", None),
    (r"(pictures?|images?|photos?|صور|الصور).{0,14}(to|into|إلى|الى|ل|في)\s*(one )?(pdf|بي دي اف)", "pdf.images_to_pdf", None),
    (r"\btmo\b.{0,12}(to|إلى|الى|ل)\s*pdf", "convert.tmo_pdf", None),
    (r"(to|into|إلى|الى|ل)\s*tmo", "convert.to_tmo", None),
    (r"(convert|turn|save|حو[ّ]?ل|تحويل|word|وورد).{0,24}(to|into|as|إلى|الى|ل)\s*(pdf|بي دي اف)", "convert.office_pdf", None),
    (r"(merge|join|combine|ادمج|دمج|اجمع|ضم).{0,20}(pdf|ملف|files?|them|بعض)|^(merge|(ادمج|دمج|ضم|اجمع)(ها|هم)?)( في ملف واحد| together)?$", "pdf.merge", None),
    (r"(remove|delete|strip|احذف|حذف|امسح|شيل).{0,24}(metadata|hidden|author|بيانات|مخفي|المؤلف|الخصوصية)", "protect.clean", None),
    (r"(watermark|علامة مائية|علامه مائيه)(?:\s*[:\"“«]\s*(?P<text>[^\"”»]+))?", "watermark", None),
    (r"(number|ترقيم|رق[ّ]?م).{0,14}(pages?|الصفحات|صفحات)", "pdf.number", None),
    (r"(resize|shrink|تصغير|صغ[ّ]?ر|مقاس).{0,24}(images?|pictures?|photos?|الصور|صور)?.{0,10}?(?:\s(?P<edge>\d{2,5}))", "image.resize", None),
    (r"(rotate|turn|تدوير|دو[ّ]?ر|لف).{0,20}(pages?|pdf|الصفحات|صفحات)", "pdf.rotate", None),
    (r"(split|قس[ّ]?م|تقسيم)", "pdf.split", None),
    (r"(compress|smaller|reduce|اضغط|ضغط|قلل|أصغر|اصغر)", "compress", None),
    (r"(zip|7z|archive|أرشيف|ارشيف|زيب|ملف مضغوط)", "archive.create", None),
]


@api("auto.understand")
def understand(job, text, kinds=(), **unused_):
    """Match supported phrases in order. Unknown parts are reported, not guessed."""
    clean = text.translate(DIGITS).strip()
    if not clean:
        raise ToolError("Write what you want to do.", "اكتب ما تريد عمله.")
    picture = any(k in (".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp") for k in kinds)
    parts = [p.strip() for p in re.split(r"\s*(?:,|،|;|؛|\.\s|\bthen\b|\band then\b|\band\b|\bثم\b|\bوبعد(?:ين|ها)\b|\bوبعد كده\b|(?<=\s)و(?=(?:ادمج|دمج|اضغط|ضغط|احذف|حذف|حول|حوّل|رقم|قسم|صغر|علامة|نظف|إضافة|اضافة|أضف|اضف)))\s*", clean, flags=re.I) if p and p.strip()]
    steps, unknown = [], []
    for part in parts:
        for pattern, tool, _ in PHRASES:
            match = re.search(pattern, part, re.I)
            if not match:
                continue
            params = {}
            named = match.groupdict()
            if tool == "compress":
                if re.search(r"zip|أرشيف|ارشيف|ملف واحد", part, re.I):
                    tool = "archive.create"
                else:
                    tool = "image.compress" if picture and not any(s["op"].startswith("pdf.") or s["op"] in ("convert.office_pdf", "scan.searchable") for s in steps) else "pdf.compress"
            elif tool == "watermark":
                tool = "image.watermark" if picture and not any(s["op"].startswith("pdf.") for s in steps) else "pdf.watermark"
                params["text"] = (named.get("text") or "").strip() or "MoDocs"
            elif tool == "image.resize":
                params["edge"] = int(named["edge"])
            if tool == "archive.create" and "7z" in part.lower():
                params["format"] = "7z"
            steps.append(dict(op=tool, params=params) if params else dict(op=tool))
            break
        else:
            unknown.append(part)
    return dict(steps=steps, unknown=unknown)


@api("auto.phrases")
def phrases(job, **unused_):
    return dict(en=["convert to pdf, remove metadata, then compress", "resize pictures to 1600, watermark: My Shop, zip", "merge pdf then number pages", "pdf to word", "pictures to pdf then searchable pdf"],
                ar=["حوّل إلى PDF ثم احذف البيانات المخفية ثم اضغط", "صغّر الصور 1600، علامة مائية: اسم المحل، زيب", "ادمج ملفات PDF ثم ترقيم الصفحات", "PDF إلى وورد", "الصور إلى PDF ثم قابل للبحث"])
