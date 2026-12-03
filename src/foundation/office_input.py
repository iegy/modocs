"""Preflight the read-only OOXML snapshot used by the v1 PDF exporter."""
from pathlib import PurePosixPath
from xml.etree import ElementTree
from zipfile import ZipFile


def check_package(path):
    main = {".docx": "word/document.xml", ".xlsx": "xl/workbook.xml",
            ".pptx": "ppt/presentation.xml"}[path.suffix.lower()]
    with ZipFile(path) as package:
        entries = package.infolist()
        if len(entries) > 4096 or sum(i.file_size for i in entries) > 256 * 1024**2:
            raise ValueError("Package exceeds decompression budget")
        seen = set()
        for entry in entries:
            name = entry.filename
            parts = PurePosixPath(name)
            key = name.casefold()
            if parts.is_absolute() or ".." in parts.parts or "\\" in name or ":" in name or key in seen:
                raise ValueError("Ambiguous package member")
            seen.add(key)
            if entry.flag_bits & 1 or key.endswith("/vbaproject.bin") or "/activex/" in key or "/embeddings/" in key:
                raise ValueError("Encrypted or active package content")
            if key.endswith(".rels"):
                if entry.file_size > 1024**2:
                    raise ValueError("Relationship part exceeds budget")
                root = ElementTree.fromstring(package.read(entry))
                for rel in root:
                    if rel.get("TargetMode", "").lower() == "external":
                        raise ValueError("External relationship")
        if main not in package.namelist() or "[Content_Types].xml" not in package.namelist():
            raise ValueError("Missing Office package part")
