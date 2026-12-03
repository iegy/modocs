"""Review two real Arabic revisions using Writer's native commands."""
import sys
from pathlib import Path
from xml.etree import ElementTree as XML
from zipfile import ZipFile

import uno

from editor import prop, writer_review, writer_track
from office_input import check_package
from writer_input import check_odt

destination = Path(sys.argv[1]).resolve()
local = uno.getComponentContext()
resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
remote = resolver.resolve("uno:pipe,name=modocs_writer_ar;urp;StarOffice.ComponentContext")
manager = remote.ServiceManager
desktop = manager.createInstanceWithContext("com.sun.star.frame.Desktop", remote)
dispatch = manager.createInstanceWithContext("com.sun.star.frame.DispatchHelper", remote)
ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
      "t": "urn:oasis:names:tc:opendocument:xmlns:text:1.0"}

for ext, native_filter, preflight, part_name, revision in (
    ("docx", "Office Open XML Text", check_package, "word/document.xml", "w:ins"),
    ("odt", "writer8", check_odt, "content.xml", "t:changed-region"),
):
    doc = desktop.loadComponentFromURL("private:factory/swriter", "_blank", 0, ())
    try:
        doc.Text.String = "First line\nSecond line"
        view = doc.CurrentController.getViewCursor()
        assert not writer_review(doc, "accept", dispatch)["applied"]
        assert writer_track(doc, True)["enabled"]
        view.gotoEnd(False)
        view.String = " قبول"
        view.gotoStart(False)
        view.goRight(2, False)
        view.String = " رفض"
        assert not writer_track(doc, False)["enabled"]
        assert len(list(doc.Redlines.createEnumeration())) == 2
        assert writer_review(doc, "next", dispatch)["applied"] and view.String.strip() == "قبول"
        assert writer_review(doc, "previous", dispatch)["applied"] and view.String.strip() == "رفض"
        assert writer_review(doc, "next", dispatch)["applied"] and view.String.strip() == "قبول"
        assert writer_review(doc, "accept", dispatch)["applied"]
        assert writer_review(doc, "previous", dispatch)["applied"] and view.String.strip() == "رفض"
        assert writer_review(doc, "reject", dispatch)["applied"]
        assert not doc.Redlines.createEnumeration().hasMoreElements()
        doc.UndoManager.undo()
        assert len(list(doc.Redlines.createEnumeration())) == 1
        doc.UndoManager.redo()
        assert not doc.Redlines.createEnumeration().hasMoreElements()
        output = destination / f"writer-reviewed.{ext}"
        doc.storeToURL(output.as_uri(), (prop("FilterName", native_filter), prop("Overwrite", False)))
    finally:
        doc.setModified(False)
        doc.close(True)
    preflight(output)
    with ZipFile(output) as package:
        part = XML.fromstring(package.read(part_name))
    assert part.find(".//" + revision, ns) is None
    text = "".join(part.itertext())
    assert "قبول" in text and "رفض" not in text and "First line" in text, text
    print("PASS", ext, "native review navigation, accept/reject, undo/redo and independent XML readback")
