"""Keep explicit XLSX pivot grand-total labels in the live Calc model and saved package."""
from pathlib import Path
import shutil
from xml.etree import ElementTree as ET
from xml.sax.saxutils import quoteattr
from zipfile import ZipFile

from office_input import package_entries

PIVOT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.pivotTable+xml"
PIVOT_ROOT = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}pivotTableDefinition"


def definitions(package):
    manifest = package.getinfo("[Content_Types].xml")
    if manifest.file_size > 1024**2:
        raise ValueError("Content type manifest exceeds budget")
    for declaration in ET.fromstring(package.read(manifest)):
        if declaration.get("ContentType") == PIVOT_TYPE:
            name = declaration.get("PartName", "").removeprefix("/")
            with package.open(name) as stream:
                _, root = next(ET.iterparse(stream, events=("start",)))
                if root.tag != PIVOT_ROOT or not root.get("name"):
                    raise ValueError("Invalid pivot definition")
                yield name, root.attrib


def load_captions(path, document):
    with ZipFile(path) as package:
        wanted = {}
        for _, attributes in definitions(package):
            if "grandTotalCaption" in attributes:
                name = attributes["name"]
                if name in wanted:
                    raise ValueError("Ambiguous pivot table name")
                wanted[name] = attributes["grandTotalCaption"]
    if not wanted:
        return
    modified = document.isModified()
    for sheet in document.Sheets:
        tables = sheet.getDataPilotTables()
        for name in tables.ElementNames:
            if name in wanted:
                table = tables.getByName(name)
                caption = wanted.pop(name)
                if table.GrandTotalName != caption:
                    table.GrandTotalName = caption
                if table.GrandTotalName != caption:
                    raise ValueError("Calc could not retain the pivot caption")
    if wanted:
        raise ValueError("Missing pivot table after import")
    document.setModified(modified)


def save_captions(path, document):
    # Compare the live model with the staged native output before publication.
    with ZipFile(path) as package:
        entries = package_entries(package)
        parts = {}
        for member, attributes in definitions(package):
            name = attributes["name"]
            if name in parts:
                raise ValueError("Ambiguous exported pivot name")
            parts[name] = (member, attributes.get("grandTotalCaption"))
        additions = {}
        for sheet in document.Sheets:
            tables = sheet.getDataPilotTables()
            for name in tables.ElementNames:
                caption = tables.getByName(name).GrandTotalName
                if caption is None:
                    continue
                if name not in parts:
                    raise ValueError("Export dropped a captioned pivot table")
                member, exported = parts[name]
                if exported is None:
                    additions[member] = caption
                elif caption != exported:
                    raise ValueError("Inconsistent exported pivot caption")
        if not additions:
            return
        staged = Path(path).with_suffix(".pivot-tmp")
        with ZipFile(staged, "x") as corrected:
            for entry in entries:
                with package.open(entry) as source, corrected.open(entry, "w") as target:
                    if entry.filename in additions:
                        # Only edit the opening element emitted by the native exporter.
                        # Preserve its other attributes, prefixes and remaining XML bytes.
                        header = source.read(4096)
                        marker = b"<pivotTableDefinition "
                        start = header.find(marker)
                        if start < 0 or header[:start].strip() not in (
                                b'', b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'):
                            raise ValueError("Unrecognized native pivot XML header")
                        cut = start + len(marker)
                        attr = "grandTotalCaption=" + quoteattr(additions[entry.filename]) + " "
                        target.write(header[:cut] + attr.encode("utf-8") + header[cut:])
                    shutil.copyfileobj(source, target, 65536)
    staged.replace(path)
