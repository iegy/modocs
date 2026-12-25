"""Real engine: Arabic without a stated language is Arabic in documents, and spreadsheets do not load the dictionary."""
from pathlib import Path
import sys
import time
from tempfile import TemporaryDirectory

sys.path.insert(0, sys.argv[1])
from editor import Editor, prop  # noqa: E402
from worker import contain_process_tree  # noqa: E402
import uno  # noqa: E402

contain_process_tree()
with TemporaryDirectory(prefix="modocs-locale-", ignore_cleanup_errors=True) as folder:
    program = Path(sys.argv[1]).resolve().parent / "runtime" / "program"
    engine = Editor(program, Path(folder).resolve())

    def language(url, wanted):
        engine.arabic_by_default(wanted)
        doc = engine.desktop.loadComponentFromURL(url, "_blank", 0, (prop("Hidden", True),))
        try:
            place = doc.Sheets.getByIndex(0).getCellByPosition(0, 0) if hasattr(doc, "Sheets") else doc.createInstance("com.sun.star.text.Defaults")
            return place.CharLocaleComplex.Language
        finally:
            doc.close(True)

    found = [language("private:factory/swriter", True), language("private:factory/scalc", False), language("private:factory/swriter", True)]
    print("languages", found)
    engine.load_arabic_dictionary()
    checker = engine.service("com.sun.star.linguistic2.LinguServiceManager").getSpellChecker()
    started = time.monotonic()
    known = uno.invoke(checker, "isValid", ("مدرسة", uno.Any("short", 0x0C01), ()))
    waited = time.monotonic() - started
    print(f"second Arabic word: known={known}, {waited:.2f} s")
    engine.desktop.terminate()
    engine.office.wait(timeout=15)
    if found[0] != "ar" or found[2] != "ar" or found[1] == "ar":
        raise SystemExit("Unexpected default languages: " + repr(found))
    if not known or waited > 0.2:
        raise SystemExit("The Arabic dictionary was not loaded ahead of typing")
