from pathlib import Path
from sys import argv
from tempfile import TemporaryDirectory
from time import sleep
from xml.etree import ElementTree
from zipfile import ZipFile

import uno
from com.sun.star.connection import NoConnectException

from editor import prop
from session_files import FORMATS, WRITER_TEMPLATES, snapshot, validate_editable

fixtures = Path(argv[1]).resolve()
output = Path(argv[2]).resolve()
context = uno.getComponentContext()
resolver = context.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", context)
for _ in range(50):
    try:
        remote = resolver.resolve("uno:pipe,name=modocs_writer_validation;urp;StarOffice.ComponentContext")
        break
    except NoConnectException:
        sleep(0.1)
else:
    raise RuntimeError("No native Writer connection")
desktop = remote.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", remote)
try:
    for extension, (native_filter, target) in WRITER_TEMPLATES.items():
        source = fixtures / ("bilingual" + extension)
        before = source.read_bytes()
        with TemporaryDirectory() as folder:
            copy = snapshot(source, Path(folder))
            options = (prop("FilterName", native_filter), prop("AsTemplate", True),
                       prop("MacroExecutionMode", uno.getConstantByName("com.sun.star.document.MacroExecMode.NEVER_EXECUTE")),
                       prop("UpdateDocMode", uno.getConstantByName("com.sun.star.document.UpdateDocMode.NO_UPDATE")))
            doc = desktop.loadComponentFromURL(copy.as_uri(), "_blank", 0, options)
            try:
                assert not doc.getURL(), "Template still has the original file URL"
                published = output / ("created-from-template" + target)
                doc.storeToURL(published.as_uri(), (prop("FilterName", FORMATS[target]), prop("Overwrite", False)))
                validate_editable(published)
                part = "content.xml" if target == ".odt" else "word/document.xml"
                with ZipFile(published) as archive:
                    text = "".join(ElementTree.fromstring(archive.read(part)).itertext())
                assert "Mo Writer bilingual document" in text and "مُستند عربي تجريبي" in text
            finally:
                doc.setModified(False)
                doc.close(True)
        assert source.read_bytes() == before
        print(f"PASS native {extension} created an untitled editable {target} without modifying the template")
finally:
    desktop.terminate()
