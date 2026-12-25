"""Writes the simple pages that the PDF reader makes as a Word file, for a phone that has no converter to call.

It knows headings, paragraphs, lists, tables, bold, italic, underline and strike, in both directions. Pictures are left out.
"""
from pathlib import Path
from xml.sax.saxutils import escape
import zipfile

NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
MARKS = {"b": "<w:b/><w:bCs/>", "strong": "<w:b/><w:bCs/>", "i": "<w:i/><w:iCs/>", "em": "<w:i/><w:iCs/>", "u": '<w:u w:val="single"/>', "s": "<w:strike/>"}
SIZES = {"h1": 36, "h2": 30, "h3": 26, "h4": 24, "h5": 24, "h6": 24}


def run(text, marks, right):
    if not text:
        return ""
    inner = "</w:t><w:br/><w:t xml:space=\"preserve\">".join(escape(part) for part in text.split("\n"))
    # The order of these properties is fixed by the format.
    return f'<w:r><w:rPr>{"".join(sorted(marks, key=list(MARKS.values()).index))}{"<w:rtl/>" if right else ""}</w:rPr><w:t xml:space="preserve">{inner}</w:t></w:r>'


def runs(node, marks, right):
    marks = marks | {MARKS[node.tag]} if node.tag in MARKS else marks
    out = run("\n" if node.tag == "br" else node.text or "", marks, right)
    for child in node:
        if child.tag not in ("ul", "ol", "p"):
            out += runs(child, marks, right)
            out += run(child.tail or "", marks, right)
    return out


def paragraph(node, right, prefix=""):
    right = node.get("dir", "rtl" if right else "ltr") == "rtl"
    style = f'<w:pStyle w:val="Heading{node.tag[1]}"/>' if node.tag in SIZES else ""
    return f'<w:p><w:pPr>{style}{"<w:bidi/>" if right else ""}</w:pPr>{run(prefix, set(), right)}{runs(node, set(), right)}</w:p>'


def body(node, right):
    out = ""
    for child in node:
        if child.tag in SIZES or child.tag in ("p", "pre"):
            out += paragraph(child, right)
        elif child.tag == "table":
            out += table(child, right)
        elif child.tag in ("ul", "ol"):
            for number, item in enumerate(child, 1):
                mark = "• " if child.tag == "ul" else f"{number}. "
                inner = item.find("p")
                out += paragraph(item if inner is None else inner, right, mark)
        elif isinstance(child.tag, str):
            out += body(child, right)
    return out


def table(node, right):
    rows = [[cell for cell in row if cell.tag in ("td", "th")] for row in node.iter("tr")]
    width = 9638 // max(1, max((sum(int(c.get("colspan", 1)) for c in row) for row in rows), default=1))
    edges = "".join(f'<w:{side} w:val="single" w:sz="4" w:space="0" w:color="808080"/>' for side in ("top", "left", "bottom", "right", "insideH", "insideV"))
    out = f'<w:tbl><w:tblPr>{"<w:bidiVisual/>" if right else ""}<w:tblW w:w="0" w:type="auto"/><w:tblBorders>{edges}</w:tblBorders></w:tblPr>'
    for row in rows:
        out += "<w:tr>"
        for cell in row:
            span = int(cell.get("colspan", 1))
            grid = f'<w:gridSpan w:val="{span}"/>' if span > 1 else ""
            out += f'<w:tc><w:tcPr><w:tcW w:w="{width * span}" w:type="dxa"/>{grid}</w:tcPr>{body(cell, right) or "<w:p/>"}</w:tc>'
        out += "</w:tr>"
    return out + "</w:tbl><w:p/>"


def write(page, target):
    from lxml import html
    root = html.fromstring(page.encode("utf-8"), parser=html.HTMLParser(encoding="utf-8"))
    holder = root.find("body")
    right = holder.get("dir") == "rtl"
    section = f'<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="567" w:footer="567" w:gutter="0"/>{"<w:bidi/>" if right else ""}</w:sectPr>'
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    styles = "".join(f'<w:style w:type="paragraph" w:styleId="Heading{n}"><w:name w:val="heading {n}"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:pPr><w:keepNext/><w:spacing w:before="240" w:after="120"/><w:outlineLvl w:val="{n - 1}"/></w:pPr>'
                     f'<w:rPr><w:b/><w:bCs/><w:sz w:val="{SIZES[f"h{n}"]}"/><w:szCs w:val="{SIZES[f"h{n}"]}"/></w:rPr></w:style>' for n in range(1, 7))
    parts = {
        "[Content_Types].xml": f'{head}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>',
        "_rels/.rels": f'{head}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        "word/_rels/document.xml.rels": f'{head}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>',
        "word/styles.xml": f'{head}<w:styles {NS}><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Arial"/><w:sz w:val="24"/><w:szCs w:val="24"/><w:lang w:val="en-US" w:bidi="ar-EG"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
                           f'<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>{styles}</w:styles>',
        "word/document.xml": f"{head}<w:document {NS}><w:body>{body(holder, right)}{section}</w:body></w:document>",
    }
    with zipfile.ZipFile(Path(target), "w", zipfile.ZIP_DEFLATED) as archive:
        for name, text in parts.items():
            archive.writestr(name, text)
