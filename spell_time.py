from pathlib import Path
import sys, time
from tempfile import TemporaryDirectory
sys.path.insert(0, sys.argv[1])
from editor import Editor, prop
from worker import contain_process_tree
import uno
contain_process_tree()
with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
    engine = Editor(Path(sys.argv[1]).resolve().parent / "runtime" / "program", Path(folder).resolve())
    t = time.monotonic(); spell = engine.service("com.sun.star.linguistic2.LinguServiceManager").getSpellChecker(); print("SPELL manager", round(time.monotonic() - t, 2))
    for lang, country, word in (("en", "US", "house"), ("hi", "IN", "मकान"), ("ar", "EG", "مستند"), ("ar", "EG", "كتاب"), ("ar", "SA", "كتاب"), ("en", "US", "table")):
        place = uno.createUnoStruct("com.sun.star.lang.Locale"); place.Language, place.Country = lang, country
        t = time.monotonic(); ok = spell.isValid(word, place, ()); print("SPELL", lang, country, ok, round(time.monotonic() - t, 2), "s has", spell.hasLocale(place))
    engine.desktop.terminate(); engine.office.wait(timeout=15)
