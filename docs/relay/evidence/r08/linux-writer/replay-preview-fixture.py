import sys
from pathlib import Path

import uno

from editor import prop, writer_rtl_defaults
local = uno.getComponentContext()
resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
remote = resolver.resolve("uno:pipe,name=modocs_writer_ar;urp;StarOffice.ComponentContext")
manager = remote.ServiceManager
desktop = manager.createInstanceWithContext("com.sun.star.frame.Desktop", remote)
doc = desktop.loadComponentFromURL("private:factory/swriter", "_blank", 0, ())
try:
    writer_rtl_defaults(doc)
    doc.Text.String = "Mo Writer virtual print\nمُستند عربي للطباعة"
    view = doc.CurrentController.getViewCursor()
    view.gotoEnd(False)
    helper = manager.createInstanceWithContext("com.sun.star.frame.DispatchHelper", remote)
    helper.executeDispatch(doc.CurrentController.Frame, ".uno:InsertPagebreak", "", 0, ())
    view.String = "Mo Writer second preview page\nصفحة المعاينة الثانية"
    path = Path(sys.argv[1]).resolve()
    doc.storeToURL(path.as_uri(), (prop("FilterName", "writer_pdf_Export"), prop("Overwrite", True)))
    doc.storeToURL(Path(sys.argv[2]).resolve().as_uri(), (prop("FilterName", "writer8"), prop("Overwrite", True)))
finally:
    doc.setModified(False)
    doc.close(True)
