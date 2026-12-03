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
    base = {"match_case": False, "undo_label": "استبدال التحديد"}
    assert writer_search(doc, dict(base, query="عبارة غير موجودة"))["state"] == "missing"
    assert writer_search(doc, dict(base, query="تجريبي"))["state"] == "found"
    assert writer_search(doc, dict(base, query="تجريبي", replacement="نهائي"))["state"] == "replaced"
    assert "مُستند عربي نهائي" in doc.Text.String
    undos = doc.getUndoManager()
    undos.undo()
    assert "مُستند عربي تجريبي" in doc.Text.String
    undos.redo()
    assert "مُستند عربي نهائي" in doc.Text.String
    print("PASS native Writer find, replace, one-group undo and redo")
    writer_insert(doc, {"kind": "comment", "value": "تعليق على المحتوى", "undo_label": "إضافة تعليق"})
    writer_insert(doc, {"kind": "table", "rows": 2, "columns": 3, "undo_label": "إدراج جدول"})
    doc.storeToURL(output.as_uri(), (prop("FilterName", "writer8"), prop("Overwrite", False)))
    check_odt(output)
    with ZipFile(output) as archive:
        xml = ElementTree.fromstring(archive.read("content.xml"))
    ns = {"table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
          "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0"}
    grid = xml.find(".//table:table", ns)
    assert grid is not None
    columns = sum(int(column.get("{" + ns["table"] + "}number-columns-repeated", 1))
                  for column in grid.findall("table:table-column", ns))
    rows = sum(int(row.get("{" + ns["table"] + "}number-rows-repeated", 1))
               for row in grid.findall("table:table-row", ns))
    assert (rows, columns) == (2, 3), (rows, columns)
    annotation = xml.find(".//office:annotation", ns)
    assert annotation is not None and "تعليق على المحتوى" in "".join(annotation.itertext())
    text = "".join(xml.itertext())
    assert "Mo Writer bilingual document" in text and "مُستند عربي نهائي" in text
    print("PASS independent ODF inspection of the native table, Arabic comment and preserved bilingual text")
finally:
    doc.setModified(False)
    doc.close(True)
    desktop.terminate()
