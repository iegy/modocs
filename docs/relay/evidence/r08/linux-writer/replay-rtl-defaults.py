"""Verify Arabic document direction under an initially LTR Writer profile."""
import sys
from pathlib import Path
from xml.etree import ElementTree as XML
from zipfile import ZipFile

import uno

from editor import prop, writer_page_style, writer_rtl_defaults
from office_input import check_package
from writer_input import check_doc, check_odt, check_rtf

destination = Path(sys.argv[1]).resolve()
local = uno.getComponentContext()
resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
remote = resolver.resolve("uno:pipe,name=modocs_writer_ar;urp;StarOffice.ComponentContext")
desktop = remote.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", remote)
rt = uno.getConstantByName("com.sun.star.text.WritingMode2.RL_TB")
lt = uno.getConstantByName("com.sun.star.text.WritingMode2.LR_TB")
protected = (
    prop("MacroExecutionMode", uno.getConstantByName("com.sun.star.document.MacroExecMode.NEVER_EXECUTE")),
    prop("UpdateDocMode", uno.getConstantByName("com.sun.star.document.UpdateDocMode.NO_UPDATE")),
)

for ext, native_filter, check in (
    ("docx", "Office Open XML Text", check_package), ("odt", "writer8", check_odt),
    ("doc", "MS Word 97", check_doc), ("rtf", "Rich Text Format", check_rtf),
):
    doc = desktop.loadComponentFromURL("private:factory/swriter", "_blank", 0, ())
    output = destination / f"writer-rtl.{ext}"
    try:
        standard = doc.StyleFamilies.getByName("ParagraphStyles").getByName("Standard")
        writer_page_style(doc).WritingMode = lt
        standard.WritingMode = lt
        doc.UndoManager.clear()
        doc.setModified(False)
        writer_rtl_defaults(doc)
        assert not doc.isModified() and not doc.UndoManager.isUndoPossible()
        assert doc.Text.createTextCursor().WritingMode == rt and writer_page_style(doc).WritingMode == rt
        doc.Text.String = "مستند عربي\nArabic mixed 123"
        doc.storeToURL(output.as_uri(), (prop("FilterName", native_filter), prop("Overwrite", False)))
    finally:
        doc.setModified(False)
        doc.close(True)
    check(output)
    loaded = desktop.loadComponentFromURL(output.as_uri(), "_blank", 0, protected)
    try:
        assert loaded.Text.String == "مستند عربي\nArabic mixed 123"
        assert loaded.Text.createTextCursor().WritingMode == rt and writer_page_style(loaded).WritingMode == rt
    finally:
        loaded.close(True)
    if ext == "docx":
        w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        with ZipFile(output) as archive:
            document = XML.fromstring(archive.read("word/document.xml"))
            styles = XML.fromstring(archive.read("word/styles.xml"))
        assert document.find(f".//{w}sectPr/{w}bidi") is not None
        assert styles.find(f".//{w}pPr/{w}bidi[@{w}val='1']") is not None
    elif ext == "odt":
        o = "{urn:oasis:names:tc:opendocument:xmlns:style:1.0}"
        with ZipFile(output) as archive:
            styles = XML.fromstring(archive.read("styles.xml"))
        assert styles.find(f".//{o}page-layout-properties[@{o}writing-mode='rl-tb']") is not None
        assert styles.find(f".//{o}paragraph-properties[@{o}writing-mode='rl-tb']") is not None
    elif ext == "rtf":
        assert output.read_bytes().count(rb"\rtlpar") >= 2
    print("PASS", ext, "fresh RTL page and body survive protected write and native reopening")
