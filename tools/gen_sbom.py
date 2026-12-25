"""Write a CycloneDX list of what a Windows package contains: python tools/gen_sbom.py VERSION OUTPUT"""
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
FIXED = [
    ("LibreOffice", "26.8.3", "MPL-2.0", "https://www.libreoffice.org/"),
    ("pypdfium2", "5.13.0", "BSD-3-Clause", "https://pypi.org/project/pypdfium2/5.13.0/"),
    ("tmo-format and TMO Studio", "1.0.3", "Apache-2.0", "https://github.com/iegy/tmo"),
    ("Microsoft.Web.WebView2", "1.0.4443.33", None, "https://www.nuget.org/packages/Microsoft.Web.WebView2/1.0.4443.33"),
    ("7-Zip", "26.06", "LGPL-2.1-or-later", "https://github.com/ip7z/7zip"),
    ("Tesseract OCR", "5.5.3", "Apache-2.0", "https://github.com/tesseract-ocr/tesseract"),
    ("tessdata_best ara, eng", "e12c65a915945e4c28e237a9b52bc4a8f39a0cec", "Apache-2.0", "https://github.com/tesseract-ocr/tessdata_best"),
    ("Amiri", "1.000", "OFL-1.1", "https://github.com/aliftype/amiri"),
]


def components():
    for name, version, licence, url in FIXED:
        item = {"type": "library", "name": name, "version": version, "externalReferences": [{"type": "website", "url": url}]}
        if licence:
            item["licenses"] = [{"license": {"id": licence}}]
        yield item
    for name, version, digest in re.findall(r"^(\S+)==(\S+) --hash=sha256:(\w+)$", (ROOT / "src/tools/requirements-windows.txt").read_text(encoding="utf-8"), re.M):
        yield {"type": "library", "name": name, "version": version, "purl": f"pkg:pypi/{name}@{version}", "hashes": [{"alg": "SHA-256", "content": digest}]}


def main():
    document = {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
                "metadata": {"component": {"type": "application", "name": "MoDocs", "version": sys.argv[1], "licenses": [{"license": {"id": "MPL-2.0"}}], "supplier": {"name": "Mohammed Hussein | iegy.net"}}},
                "components": list(components())}
    Path(sys.argv[2]).write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
