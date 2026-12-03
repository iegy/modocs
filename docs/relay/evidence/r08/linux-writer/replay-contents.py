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
    from editor import writer_style, writer_contents_update
    controller = doc.CurrentController
    cursor = controller.getViewCursor()
    cursor.gotoStart(False)
    writer_style(doc, {"style": "body", "undo_label": "متن النص"})
    assert cursor.ParaStyleName == "Text body"
    writer_style(doc, {"style": "h1", "undo_label": "عنوان رئيسي ١"})
    assert cursor.ParaStyleName == "Heading 1"
    cursor.gotoEnd(False)
    doc.Text.insertControlCharacter(cursor, uno.getConstantByName("com.sun.star.text.ControlCharacter.PARAGRAPH_BREAK"), False)
    cursor.gotoEnd(False)
    writer_insert(doc, {"kind": "contents", "title": "جدول المحتويات", "undo_label": "إدراج جدول المحتويات"})
    base = {"match_case": True, "undo_label": "استبدال التحديد"}
    first = "Mo Writer bilingual document"
    revised = "Mo Writer revised heading"
    cursor.gotoStart(False)
    assert writer_search(doc, dict(base, query=first))["state"] == "found"
    assert writer_search(doc, dict(base, query=first, replacement=revised))["state"] == "replaced"
    writer_contents_update(doc)
    doc.storeToURL(output.as_uri(), (prop("FilterName", "writer8"), prop("Overwrite", False)))
    check_odt(output)
    with ZipFile(output) as package:
        content = ElementTree.fromstring(package.read("content.xml"))
    ns = {"text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0"}
    assert any("".join(node.itertext()) == revised for node in content.findall(".//text:h", ns))
    contents = content.find(".//text:table-of-content", ns)
    assert contents is not None
    saved = "".join(contents.itertext())
    assert "جدول المحتويات" in saved and revised in saved and first not in saved, saved
    print("PASS native Writer heading style and an updated Arabic table of contents inspected in saved ODF XML")
finally:
    doc.setModified(False)
    doc.close(True)
    desktop.terminate()
