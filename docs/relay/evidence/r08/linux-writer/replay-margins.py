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
    from editor import writer_page, writer_track
    controller = doc.CurrentController
    cursor = controller.getViewCursor()
    style = doc.getStyleFamilies().getByName("PageStyles").getByName(cursor.PageStyleName)
    old_size = (style.Width, style.Height)
    writer_page(doc, {"mode": "landscape", "undo_label": "أفقي"})
    assert style.IsLandscape and (style.Width, style.Height) == old_size[::-1], (style.Width, style.Height)
    writer_page(doc, {"mode": "header", "undo_label": "رأس الصفحة"})
    cursor.String = "رأس الصفحة"
    assert style.HeaderIsOn and style.HeaderText.String == "رأس الصفحة"
    writer_page(doc, {"mode": "footer", "undo_label": "تذييل الصفحة"})
    cursor.String = "تذييل الصفحة"
    assert style.FooterIsOn and style.FooterText.String == "تذييل الصفحة"
    measured = writer_page(doc, {"mode": "measure"})
    values = {"mode": "margins", "style": measured["style"], "left": 1200,
              "right": 2100, "top": 1500, "bottom": 1900, "undo_label": "الهوامش"}
    writer_page(doc, values)
    stored = (style.LeftMargin, style.RightMargin, style.TopMargin, style.BottomMargin)
    print("Stored hundredths of a millimeter", stored)
    assert all(abs(a-b) <= 1 for a,b in zip(stored,(1200,2100,1500,1900))), stored
    try:
        writer_page(doc, dict(values, left=style.Width))
    except ValueError:
        pass
    else:
        raise AssertionError("Unsafe margins accepted")
    assert style.LeftMargin == stored[0]
    print("PASS native page orientation, editable Arabic header and footer, and bounded margins")
    assert writer_track(doc, True)["enabled"]
    cursor.gotoRange(doc.Text.getEnd(), False)
    cursor.String = "تغيير متعقّب"
    doc.storeToURL(output.as_uri(), (prop("FilterName", "writer8"), prop("Overwrite", False)))
    check_odt(output)
    with ZipFile(output) as package:
        content = ElementTree.fromstring(package.read("content.xml"))
        styles = ElementTree.fromstring(package.read("styles.xml"))
    ns = {"text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
          "style": "urn:oasis:names:tc:opendocument:xmlns:style:1.0"}
    assert content.find(".//text:changed-region/text:insertion", ns) is not None
    assert "تغيير متعقّب" in "".join(content.itertext())
    assert "رأس الصفحة" in "".join(styles.find(".//style:header", ns).itertext())
    assert "تذييل الصفحة" in "".join(styles.find(".//style:footer", ns).itertext())
    print("PASS independent ODF inspection of real tracked text, header and footer")
finally:
    doc.setModified(False)
    doc.close(True)
    desktop.terminate()
