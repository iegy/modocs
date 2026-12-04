from pathlib import Path
from time import sleep
import sys
from zipfile import ZipFile
from xml.etree import ElementTree
import uno
from com.sun.star.connection import NoConnectException
from editor import prop, writer_insert, writer_search
from writer_input import check_odt

root = Path(__file__).parent
output = Path(sys.argv[1]).resolve()
context = uno.getComponentContext()
resolver = context.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", context)
for attempt in range(50):
    try:
        remote = resolver.resolve("uno:pipe,name=modocs_writer_validation;urp;StarOffice.ComponentContext")
        break
    except NoConnectException:
        sleep(0.1)
else:
    raise RuntimeError("No native Writer connection")
desktop = remote.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", remote)
doc = desktop.loadComponentFromURL((root / "native/bilingual.odt").as_uri(), "_blank", 0,
                                  (prop("MacroExecutionMode", uno.getConstantByName("com.sun.star.document.MacroExecMode.NEVER_EXECUTE")),
                                   prop("UpdateDocMode", uno.getConstantByName("com.sun.star.document.UpdateDocMode.NO_UPDATE"))))
try:
    from editor import writer_spell
    controller = doc.CurrentController
    checker = remote.ServiceManager.createInstanceWithContext(
        "org.openoffice.lingu.MySpellSpellChecker", remote)
    locale = uno.createUnoStruct("com.sun.star.lang.Locale")
    locale.Language, locale.Country = "ar", "EG"
    assert checker.hasLocale(locale), "The pinned Arabic dictionary must be registered"
    config = {"match_case": True, "undo_label": "تصحيح الإملاء"}
    view = controller.getViewCursor()
    for valid, invalid in (("العربية", "العرببية"), ("document", "documment")):
        view.gotoRange(doc.Text.getEnd(), False)
        doc.Text.insertControlCharacter(view, uno.getConstantByName("com.sun.star.text.ControlCharacter.PARAGRAPH_BREAK"), False)
        view.gotoRange(doc.Text.getEnd(), False)
        view.String = invalid
        view.gotoRange(doc.Text.getEnd(), False)
        view.goLeft(2, False)
        attempt = writer_spell(doc, checker)
        assert attempt["state"] == "suggestions" and valid in attempt["suggestions"], attempt
        assert writer_search(doc, dict(config, query=invalid, replacement=valid))["state"] == "replaced"
        view.goLeft(2, False)
        assert writer_spell(doc, checker)["state"] == "valid"
        print("PASS native spelling finds and applies", valid)
    doc.storeToURL(output.as_uri(), (prop("FilterName", "writer8"), prop("Overwrite", False)))
    check_odt(output)
    with ZipFile(output) as package:
        actual = "".join(ElementTree.fromstring(package.read("content.xml")).itertext())
    assert "العربية" in actual and "العرببية" not in actual and "documment" not in actual
    print("PASS independent ODF readback contains the applied Arabic and English spelling corrections")
finally:
    doc.setModified(False)
    doc.close(True)
    desktop.terminate()
