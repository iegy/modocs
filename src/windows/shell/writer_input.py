"""Preflight Writer files before UNO opens or MoDocs publishes them."""
from mmap import ACCESS_READ, mmap
from pathlib import PurePosixPath
import re
from stat import S_ISLNK
from urllib.parse import unquote, urlsplit
from xml.etree.ElementTree import XMLParser
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from office_input import ActiveContentError, ExternalLinkError, package_entries

ODT_MIME = "application/vnd.oasis.opendocument.text"
OFFICE = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
MANIFEST = "{urn:oasis:names:tc:opendocument:xmlns:manifest:1.0}"
SCRIPT = "{urn:oasis:names:tc:opendocument:xmlns:script:1.0}"
DRAW = "{urn:oasis:names:tc:opendocument:xmlns:drawing:1.0}"
FORM = "{urn:oasis:names:tc:opendocument:xmlns:form:1.0}"
TEXT = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
HREF = "{http://www.w3.org/1999/xlink}href"
RTF_HEADER = re.compile(rb"\{\\rtf1(?![A-Za-z0-9])")
RTF_TOKEN = re.compile(
    rb"\\(?P<word>[A-Za-z]{1,32})(?![A-Za-z])(?:-?[0-9]{1,10})?(?!-?[0-9]) ?"
    rb"|\\(?:'[0-9A-Fa-f]{2}|[^A-Za-z0-9'])|[{}\\]"
)
RTF_TRAILING = re.compile(rb"[\r\n\t ]*")
RTF_ACTIVE = {
    b"bin", b"datastore", b"field", b"fldinst", b"filetbl", b"htmltag", b"nextfile",
    b"objattph", b"objautlink", b"objdata", b"object", b"objlink", b"template",
}


class OdtXml:
    """Validate in parser callbacks to avoid holding a second document model."""

    def __init__(self, members):
        self.members = members
        self.root = None
        self.stack = []
        self.text_body = False
        self.manifest_type = None

    def start(self, tag, attributes):
        if len(self.stack) >= 256:
            raise ValueError("ODF XML nesting exceeds budget")
        if self.root is None:
            self.root = tag
        if (tag.startswith((SCRIPT, FORM)) or tag in {
                OFFICE + "script", OFFICE + "event-listeners", MANIFEST + "encryption-data",
                DRAW + "object", DRAW + "object-ole", DRAW + "plugin", DRAW + "applet", DRAW + "floating-frame",
                TEXT + "dde-connection", TEXT + "dde-connection-decl", TEXT + "execute-macro"}):
            raise ActiveContentError("Unsupported ODF active or encrypted content")
        if tag == OFFICE + "text" and self.stack == [OFFICE + "document-content", OFFICE + "body"]:
            self.text_body = True
        self.stack.append(tag)
        if tag == MANIFEST + "file-entry":
            path = attributes.get(MANIFEST + "full-path", "")
            if path == "/":
                self.manifest_type = attributes.get(MANIFEST + "media-type")
            elif path not in self.members:
                raise ValueError("ODF manifest refers to an absent package member")
            media_type = attributes.get(MANIFEST + "media-type", "")
            if "oleobject" in media_type.casefold():
                raise ActiveContentError("ODF embedded object")
        href = attributes.get(HREF)
        if href:
            uri = urlsplit(href)
            member = unquote(uri.path).removeprefix("./")
            if (uri.scheme or uri.netloc or uri.query or member and member not in self.members
                    or not member and not uri.fragment):
                raise ExternalLinkError("External or unresolved ODF link")

    def end(self, tag):
        self.stack.pop()

    def doctype(self, name, public_id, system_id):
        raise ActiveContentError("ODF document type declaration")


def check_odt(path):
    with ZipFile(path) as package:
        entries = package_entries(package)
        if (not entries or entries[0].filename != "mimetype" or entries[0].header_offset != 0
                or entries[0].compress_type != ZIP_STORED):
            raise ValueError("ODF package is missing its leading media type")
        if entries[0].file_size != len(ODT_MIME) or package.read(entries[0]) != ODT_MIME.encode("ascii"):
            raise ValueError("Expected an ODF text document")
        members = {entry.filename for entry in entries}
        for name in tuple(members):
            # ODF manifests can declare a directory implied by its descendants.
            path = PurePosixPath(name)
            if len(name) > 1024 or len(path.parts) > 32 or path.as_posix() != name.rstrip("/"):
                raise ValueError("Unsupported ODF package path")
            members.update(parent.as_posix() + "/" for parent in path.parents if parent.name)
        roots = {"content.xml": OFFICE + "document-content", "META-INF/manifest.xml": MANIFEST + "manifest"}
        if not roots.keys() <= members:
            raise ValueError("Missing ODF document or manifest")
        for entry in entries:
            name = entry.filename.casefold()
            if (entry.compress_type not in (ZIP_DEFLATED, ZIP_STORED) or S_ISLNK(entry.external_attr >> 16)
                    or any(ord(character) < 32 for character in entry.orig_filename)):
                raise ValueError("Unsupported ODF archive member")
            if (name.split("/", 1)[0] in {"basic", "scripts"} or name.startswith("meta-inf/") and "signatures" in name):
                raise ActiveContentError("ODF script or signature cannot safely round-trip")
            if name.endswith((".svg", ".svgz")):
                raise ActiveContentError("ODF vector image requires dedicated validation")
            if not name.endswith((".xml", ".rdf")):
                continue
            # LibreOffice uses an empty file here for default accelerator settings.
            if name == "configurations2/accelerator/current.xml" and not entry.file_size:
                continue
            if entry.file_size > 32 * 1024**2:
                raise ValueError("ODF XML exceeds size budget")
            target = OdtXml(members)
            parser = XMLParser(target=target)
            with package.open(entry) as stream:
                while chunk := stream.read(65536):
                    parser.feed(chunk)
            parser.close()
            if entry.filename in roots and target.root != roots[entry.filename]:
                raise ValueError("Unexpected ODF XML root")
            if entry.filename == "content.xml" and not target.text_body:
                raise ValueError("ODF package does not contain a Writer body")
            if entry.filename == "META-INF/manifest.xml" and target.manifest_type != ODT_MIME:
                raise ValueError("ODF manifest media type does not match Writer")


def check_rtf(path):
    # A mapped file avoids allocating a second copy of large hex-encoded images.
    # Rich Text control symbols consume escaped braces and quoted bytes first.
    with path.open("rb") as stream, mmap(stream.fileno(), 0, access=ACCESS_READ) as document:
        if not RTF_HEADER.match(document):
            raise ValueError("Expected an RTF 1 document")
        depth = 0
        for match in RTF_TOKEN.finditer(document):
            word = match["word"]
            if word:
                if word.lower() in RTF_ACTIVE:
                    raise ActiveContentError("RTF fields, embedded objects or binary controls")
                continue
            token = match.group()
            if token == b"{":
                depth += 1
                if depth > 256:
                    raise ValueError("RTF group nesting exceeds budget")
            elif token == b"}":
                depth -= 1
                if depth == 0:
                    if not RTF_TRAILING.fullmatch(document, match.end()):
                        raise ValueError("Unexpected trailing RTF data")
                    return
            elif token == b"\\":
                raise ValueError("Malformed RTF control")
        raise ValueError("Unclosed RTF document")
