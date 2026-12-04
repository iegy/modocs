"""Bounded preflight of passive Excel 97–2003 worksheet streams."""
from struct import unpack_from

from office_input import ActiveContentError, ExternalLinkError

# MS-XLS record identifiers for cell values, layout, styles, print settings,
# calculation settings, workbook windows and sheet protection.
PASSIVE = {
    0x000C, 0x000D, 0x000E, 0x000F, 0x0010, 0x0011, 0x0012, 0x0013, 0x0014, 0x0015,
    0x001D, 0x0022, 0x0026, 0x0027, 0x0028, 0x0029, 0x002A, 0x002B, 0x0031, 0x003D,
    0x0040, 0x0041, 0x0042, 0x0055, 0x005C, 0x005F, 0x0063, 0x007D, 0x0080, 0x0082,
    0x0083, 0x0084, 0x008C, 0x008D, 0x0092, 0x009C, 0x00A1, 0x00BD, 0x00BE, 0x00C1,
    0x00DA, 0x00DD, 0x00E0, 0x00E1, 0x00E2, 0x00E5, 0x00FC, 0x00FD, 0x00FF,
    0x013D, 0x0160, 0x0161, 0x01AF, 0x01B7, 0x01BC, 0x01C0, 0x01C1, 0x0200,
    0x0201, 0x0203, 0x0204, 0x0205, 0x0207, 0x0208, 0x020B, 0x0225, 0x023E,
    0x027E, 0x0293, 0x041E, 0x0863, 0x0867,
}

# Documented BIFF built-in functions with no external inputs (COUNT through
# SUM, AVERAGE, MIN/MAX, arithmetic, string and date operations).
FUNCTIONS = {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 15, 16, 17, 18, 19, 20, 21, 22,
             24, 25, 26, 27, 32, 33, 34, 35, 36, 37, 38, 39, 65, 66, 67, 68,
             69, 70, 71, 72, 73, 74, 97, 98, 99, 100, 101, 109, 115, 116, 117}


def check_tokens(record, *, shared=False):
    pos = 0
    while pos < len(record):
        token = record[pos]
        pos += 1
        if token >= 0x80:
            raise ValueError("Invalid formula token")
        kind = ((token & 0x1F) | 0x20) if token >= 0x20 else token
        if 0x03 <= kind <= 0x16:
            continue
        if kind in (0x21, 0x22):
            if kind == 0x22:  # Variable-arity functions carry an argument count.
                pos += 1
            if pos + 2 > len(record) or unpack_from("<H", record, pos)[0] not in FUNCTIONS:
                raise ActiveContentError("Unverified binary formula function")
            pos += 2
        elif kind == 0x19 and record[pos:pos+3] == b"\x10\0\0":
            pos += 3  # Optimized SUM attribute.
        elif kind in (0x1C, 0x1D, 0x1E, 0x1F, 0x24, 0x25):
            pos += {0x1C: 1, 0x1D: 1, 0x1E: 2, 0x1F: 8, 0x24: 4, 0x25: 8}[kind]
        elif shared and kind in (0x2C, 0x2D):
            pos += 4 if kind == 0x2C else 8  # Relative cell or range in a shared expression.
        elif kind == 0x17 and pos + 2 <= len(record) and record[pos+1] in (0, 1):
            pos += 2 + record[pos] * (1 + record[pos+1])
        else:
            raise ActiveContentError("Unverified binary formula reference")
        if pos > len(record):
            raise ValueError("Incomplete binary formula token")


class SharedFormulas:
    """Resolve BIFF8 shared expressions within one worksheet in cell order."""

    def __init__(self):
        self.anchor = None
        self.groups = {}

    def formula(self, record):
        if len(record) <= 22 or unpack_from("<H", record, 20)[0] != len(record) - 22:
            raise ValueError("Unsupported or incomplete binary formula")
        tokens = record[22:]
        if not unpack_from("<H", record, 14)[0] & 8:
            check_tokens(tokens)
            return
        if len(tokens) != 5 or tokens[0] != 1:
            raise ValueError("Invalid shared formula reference")
        cell = unpack_from("<HH", record)
        anchor = unpack_from("<HH", tokens, 1)
        if cell == anchor:
            if anchor in self.groups:
                raise ValueError("Duplicate shared formula anchor")
            self.anchor = anchor
            return
        if anchor not in self.groups:
            raise ValueError("Missing shared formula definition")
        last_row, last_col, previous, remaining = self.groups[anchor]
        if not (anchor[0] <= cell[0] <= last_row and anchor[1] <= cell[1] <= last_col and previous < cell):
            raise ValueError("Invalid shared formula cell")
        if remaining == 1:
            del self.groups[anchor]
        else:
            self.groups[anchor] = (last_row, last_col, cell, remaining - 1)

    def definition(self, record):
        if self.anchor is None or len(record) <= 10:
            raise ValueError("Unexpected shared formula definition")
        first_row, last_row, first_col, last_col, reserved, count, size = unpack_from("<HHBBBBH", record)
        anchor = (first_row, first_col)
        if (anchor != self.anchor or first_row > last_row or first_col > last_col or
                reserved or not 1 <= count <= (last_row-first_row+1)*(last_col-first_col+1) or
                size != len(record)-10):
            raise ValueError("Invalid shared formula bounds or length")
        check_tokens(record[10:], shared=True)
        if count > 1:
            self.groups[anchor] = (last_row, last_col, anchor, count-1)
        self.anchor = None


def check_empty_drawing(data, workbook):
    # Calc emits a drawing group and a patriarch shape even for worksheets
    # without objects. Only fixed-size geometry, group IDs and the verified
    # default palette/properties are needed for the empty drawing.
    allowed = ({0xF000, 0xF006, 0xF00B, 0xF11E} if workbook else
               {0xF002, 0xF008, 0xF003, 0xF004, 0xF009, 0xF00A})
    def walk(start, end, depth):
        while start < end:
            if depth > 4 or end-start < 8:
                raise ValueError("Invalid binary drawing container")
            flags, kind, size = unpack_from("<HHI", data, start)
            start += 8
            limit = start + size
            if limit > end or kind not in allowed:
                raise ActiveContentError("Unverified binary drawing")
            if flags & 15 == 15:
                walk(start, limit, depth+1)
            elif kind == 0xF00B:
                if data[start:limit] != bytes.fromhex("bf0008000800810109000008c00140000008"):
                    raise ActiveContentError("Unverified drawing properties")
            elif kind == 0xF00A and (size != 8 or unpack_from("<I", data, start+4)[0] != 5):
                raise ActiveContentError("Unsupported binary shape")
            start = limit
    walk(0, len(data), 0)


def conditional_region(data):
    # CondFmt contains the enclosing rectangle and a list of Ref8U ranges.
    if len(data) < 14:
        raise ValueError("Incomplete conditional formatting region")
    rules, = unpack_from("<H", data)
    first_row, last_row, first_col, last_col, count = unpack_from("<5H", data, 4)
    if (not 1 <= rules <= 3 or not count or len(data) != 14 + 8 * count or
            first_row > last_row or not first_col <= last_col < 256):
        raise ValueError("Invalid conditional formatting region")
    for pos in range(14, len(data), 8):
        top, bottom, left, right = unpack_from("<4H", data, pos)
        if not (first_row <= top <= bottom <= last_row and first_col <= left <= right <= last_col):
            raise ValueError("Invalid conditional formatting cell range")
    return rules


def check_conditional_rule(data):
    # Calc can add a fixed-size DXFFntD (118 bytes) to the pattern when
    # it rewrites an imported rule. Neither layout includes a number format.
    formats = {bytes.fromhex("ffff38200000"): 16, bytes.fromhex("ffff38240000"): 134}
    expression = formats.get(data[6:12])
    if expression is None or len(data) < expression:
        raise ValueError("Unsupported binary conditional style")
    kind, operator, first, second = unpack_from("<BBHH", data)
    if (kind != 1 or not 1 <= operator <= 8 or not first or
            (second > 0) != (operator in (1, 2)) or len(data) != expression + first + second):
        raise ValueError("Invalid binary comparison rule")
    check_tokens(data[expression:expression + first])
    if second:
        check_tokens(data[expression + first:])


def check_xls(path):
    import olefile

    if path.stat().st_size > 32 * 1024**2:
        raise ValueError("Binary spreadsheet exceeds size budget")
    allowed = {"workbook", "\x01compobj", "\x01ole", "\x05summaryinformation", "\x05documentsummaryinformation"}
    with olefile.OleFileIO(str(path), raise_defects=olefile.DEFECT_INCORRECT) as package:
        entries = package.listdir(streams=True, storages=True)
        names = {parts[0].casefold() for parts in entries if len(parts) == 1}
        if len(entries) != len(names) or "workbook" not in names or not names <= allowed:
            raise ActiveContentError("Unexpected spreadsheet storage or active streams")
        if "\x01ole" in names:
            with package.openstream("\x01Ole") as stream:
                if stream.read(21) != b"\x01\0\0\x02" + bytes(16):
                    raise ExternalLinkError("Unsupported OLE link metadata")
        with package.openstream("Workbook") as stream:
            check_workbook(stream)


def check_workbook(stream):
    section = None
    shared = SharedFormulas()
    conditional_rules = 0
    expected = set()
    seen = set()
    while header := stream.read(4):
        if len(header) != 4:
            raise ValueError("Incomplete BIFF header")
        kind, size = unpack_from("<HH", header)
        offset = stream.tell() - 4
        if size > 8224:
            raise ValueError("BIFF record exceeds size budget")
        if kind == size == 0 and section is None and seen == expected and seen:
            if any(stream.read()):
                raise ValueError("Unexpected data after workbook padding")
            break
        data = stream.read(size)
        if len(data) != size:
            raise ValueError("Incomplete BIFF record")
        if conditional_rules:
            if kind != 0x01B1:
                raise ValueError("Missing conditional formatting rule")
            check_conditional_rule(data)
            conditional_rules -= 1
            continue
        if shared.anchor is not None and kind != 0x04BC:
            raise ValueError("Expected the shared expression after its anchor")
        if kind == 0x0809:  # BOF
            if section is not None or size != 16 or unpack_from("<H", data)[0] != 0x0600:
                raise ValueError("Expected BIFF8 workbook")
            section = unpack_from("<H", data, 2)[0]
            if section != (0x0005 if offset == 0 else 0x0010):
                raise ActiveContentError("Expected workbook globals or ordinary worksheet")
            if offset:
                seen.add(offset)
        elif section is None:
            raise ValueError("Unexpected data outside a BIFF substream")
        elif kind == 0x000A and not size:
            if shared.groups:
                raise ValueError("Incomplete shared formula group")
            section = None
        elif kind == 0x0085 and section == 5 and size >= 8:  # BoundSheet8
            if data[5] != 0:
                raise ActiveContentError("Unsupported binary sheet type")
            address = unpack_from("<I", data)[0]
            if address in expected:
                raise ValueError("Duplicate worksheet address")
            expected.add(address)
        elif kind == 0x0019 and data in (b"\x00\x00", b"\x01\x00"):
            pass  # WinProtect
        elif kind in (0x001A, 0x001B) and section == 0x10:  # Manual page breaks
            if size < 2 or 2 + 6 * unpack_from("<H", data)[0] != size:
                raise ValueError("Invalid BIFF8 page break list")
            for pos in range(2, size, 6):
                index, first, last = unpack_from("<HHH", data, pos)
                if first > last or (index if kind == 0x001A else last) > 255:
                    raise ValueError("Invalid BIFF8 page break bounds")
        elif kind == 0x0081 and size == 2:  # WsBool
            if unpack_from("<H", data)[0] & 0x10:
                raise ActiveContentError("Binary dialog sheet")
        elif kind == 0x01B0 and section == 0x10:
            conditional_rules = conditional_region(data)
        elif kind == 0x0006 and section == 0x10:
            shared.formula(data)
        elif kind == 0x04BC and section == 0x10:
            shared.definition(data)
        elif kind in (0x00EB, 0x00EC):
            check_empty_drawing(data, kind == 0x00EB)
        elif kind not in PASSIVE:
            raise ActiveContentError("Unverified binary worksheet record")
    if section is not None or not seen or seen != expected:
        raise ValueError("Incomplete worksheet substreams")
