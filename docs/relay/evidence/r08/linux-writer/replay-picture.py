from pathlib import Path
from time import sleep
from tempfile import TemporaryDirectory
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
    from editor import writer_picture
    from hashlib import sha256
    provider = remote.ServiceManager.createInstanceWithContext("com.sun.star.graphic.GraphicProvider", remote)
    picture = root / "picture.png"
    original = picture.read_bytes()
    with TemporaryDirectory() as folder:
        staged = Path(folder) / "picture.png"
        staged.write_bytes(original)
        writer_picture(doc, {"path": str(staged), "undo_label": "إدراج صورة"}, provider)
    assert picture.read_bytes() == original
    doc.storeToURL(output.as_uri(), (prop("FilterName", "writer8"), prop("Overwrite", False)))
    check_odt(output)
    with ZipFile(output) as package:
        content=ElementTree.fromstring(package.read("content.xml"))
        image=content.find(".//{urn:oasis:names:tc:opendocument:xmlns:drawing:1.0}image")
        reference=image.get("{http://www.w3.org/1999/xlink}href")
        assert reference.startswith("Pictures/") and package.read(reference) == original
    print("PASS native Writer embedded the exact PNG bytes and saved after the staging image was removed")
    print("Embedded PNG SHA-256",sha256(original).hexdigest())
finally:
    doc.setModified(False)
    doc.close(True)
    desktop.terminate()
