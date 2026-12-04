"""Bounded preflight of passive Excel 97–2003 worksheet streams."""
from struct import pack, unpack_from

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


def check_tokens(record, *, shared=False, local_references=0):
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
        elif kind in (0x3A, 0x3B):  # Ref3d and Area3d must resolve within this workbook.
            if pos + 2 > len(record) or unpack_from("<H", record, pos)[0] >= local_references:
                raise ExternalLinkError("Unknown binary worksheet reference")
            pos += 6 if kind == 0x3A else 10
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

    def formula(self, record, local_references=0):
        if len(record) <= 22 or unpack_from("<H", record, 20)[0] != len(record) - 22:
            raise ValueError("Unsupported or incomplete binary formula")
        tokens = record[22:]
        if not unpack_from("<H", record, 14)[0] & 8:
            check_tokens(tokens, local_references=local_references)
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

    def definition(self, record, local_references=0):
        if self.anchor is None or len(record) <= 10:
            raise ValueError("Unexpected shared formula definition")
        first_row, last_row, first_col, last_col, reserved, count, size = unpack_from("<HHBBBBH", record)
        anchor = (first_row, first_col)
        if (anchor != self.anchor or first_row > last_row or first_col > last_col or
                reserved or not 1 <= count <= (last_row-first_row+1)*(last_col-first_col+1) or
                size != len(record)-10):
            raise ValueError("Invalid shared formula bounds or length")
        check_tokens(record[10:], shared=True, local_references=local_references)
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


def local_sheet_references(data, sheet_count):
    if not sheet_count or len(data) < 2:
        raise ExternalLinkError("Expected internal worksheet references")
    count, = unpack_from("<H", data)
    if not count or len(data) != 2 + count * 6:
        raise ValueError("Invalid worksheet reference count")
    references = []
    for pos in range(2, len(data), 6):
        book, first, last = unpack_from("<3H", data, pos)
        if book or not first <= last < sheet_count:
            raise ExternalLinkError("Expected existing local worksheets")
        references.append((first, last))
    return references


def filter_name(data, references):
    # Calc also serializes a named alias of the built-in filter range on
    # subsequent saves. Both names must resolve to the same local Area3d.
    builtin = data[:8] == bytes.fromhex("210000010b000000")
    alias = b"Excel_BuiltIn__FilterDatabase"
    name = bytes([13]) if builtin else alias
    if (len(data) != 26 + len(name) or
            not builtin and data[:8] != pack("<HBBHH", 0, 0, len(alias), 11, 0) or
            data[10:15] != bytes(5) or data[15:16 + len(name)] != name + bytes([0x3B])):
        raise ActiveContentError("Unsupported binary defined name")
    sheet, = unpack_from("<H", data, 8)
    index, top, bottom, left, right = unpack_from("<5H", data, 16 + len(name))
    if (not sheet or index >= len(references) or references[index] != (sheet - 1, sheet - 1)
            or top > bottom or not left <= right < 256):
        raise ValueError("Invalid local filter range")
    return sheet - 1, (top, bottom, left, right), builtin


class FilterButtons:
    """Read Calc's passive BIFF8 header dropdown shapes and matching Obj records."""

    def __init__(self, area):
        self.top, _, self.left, self.right = area
        self.width = self.right - self.left + 1
        self.count = 0
        self.pending = False
        self.info = False
        self.filtered = False
        self.criteria = set()

    def text_criterion(self, data):
        # AutoFilter with one equality DOPER (text), an unused second DOPER,
        # and one XLUnicodeStringNoCch. Only its text and encoding vary.
        if not self.filtered or not self.info or self.count or len(data) < 25:
            raise ValueError("Unexpected active filter criterion")
        column, flags = unpack_from("<HH", data)
        if (column >= self.width or column in self.criteria or flags != 0 or
                data[4:10] != bytes.fromhex("060200000000") or
                data[11:24] != bytes(4) + b"\x02" + bytes(8)):
            raise ValueError("Unsupported binary filter criterion")
        count, wide = data[10], data[24]
        if not count or wide not in (0, 1) or len(data) != 25 + count * (1 + wide):
            raise ValueError("Invalid binary filter text")
        data[25:].decode("utf-16le" if wide else "latin-1")
        self.criteria.add(column)

    def drawing(self, data):
        if self.pending or self.count >= self.width or not self.info:
            raise ValueError("Unexpected filter header drawing")
        # Only a host-control shape, the native fixed passive properties, an
        # anchor on this filter header, and an empty ClientData are admitted.
        if (len(data) != 96 or data[:16] != bytes.fromhex("0f0004f058000000920c0af008000000") or
                data[20:70] != bytes.fromhex(
                    "000a000053000bf01e0000007f0004010401bf0008000800bf0100000100"
                    "ff0100000800bf0300000a00000010f012000000") or
                data[88:] != bytes.fromhex("000011f000000000")):
            raise ActiveContentError("Unsupported filter drawing")
        column = self.left + self.count
        if unpack_from("<9H", data, 70) != (1, column, 0, self.top, 0, column + 1, 0, self.top + 1, 0):
            raise ValueError("Filter button outside its header")
        self.pending = True

    def object(self, data):
        # The fixed FtSbs and FtLbsData form carries neither a formula nor
        # a linked input range. Reject controls with other subrecords.
        button = (bytes.fromhex("150012001400") + pack("<H", self.count + 1) +
                  bytes.fromhex("0121") + bytes(12) + bytes.fromhex("0c001400") + bytes(20) +
                  bytes.fromhex("1300100000000000000001030000") +
                  pack("<H", 10 if self.count in self.criteria else 2) + bytes.fromhex("1400820000000000"))
        if not self.pending or data != button:
            raise ActiveContentError("Unsupported binary control")
        self.count += 1
        self.pending = False


class WorksheetDrawing:
    """Validate the OfficeArt group split across BIFF drawing records."""

    def __init__(self):
        self.size = 0
        self.expected_size = 0
        self.objects = 0
        self.expected_objects = 0
        self.next_object = None
        self.chart_expected = False
        self.charts = 0

    def fragment(self, data, buttons):
        self.size += len(data)
        if not self.objects:
            if len(data) < 80:
                raise ValueError("Incomplete worksheet drawing group")
            flags, kind, length = unpack_from("<HHI", data)
            self.expected_size = length + 8
            self.expected_objects = unpack_from("<I", data, 16)[0] - 1
            if (flags != 15 or kind != 0xF002 or not 1 <= self.expected_objects <= 65535 or
                    unpack_from("<HI", data, 10) != (0xF008, 8) or
                    unpack_from("<HHI", data, 24) != (15, 0xF003, length - 24)):
                raise ValueError("Invalid worksheet drawing group")
            check_empty_drawing(data[32:80], False)
            data = data[80:]
        self.objects += 1
        if self.size > self.expected_size or self.objects > self.expected_objects:
            raise ValueError("Unexpected worksheet drawing size")
        if len(data) == 96 and buttons is not None:
            buttons.drawing(data)
            self.next_object = "filter"
            return
        # Native chart shape with passive colour/line properties. ClientAnchor
        # describes its sheet position; ClientData itself is always empty.
        if (len(data) != 120 or data[:16] != bytes.fromhex("0f0004f070000000920c0af008000000") or
                data[20:94] != bytes.fromhex(
                    "000a000093000bf0360000007f0004010401bf000800080081014e00000883014d000008"
                    "bf0110001100c0014d000008ff01080008003f0200000200bf0300000800000010f012000000") or
                data[112:] != bytes.fromhex("000011f000000000")):
            raise ActiveContentError("Unsupported binary worksheet shape")
        flags, x1, dx1, y1, dy1, x2, dx2, y2, dy2 = unpack_from("<9H", data, 94)
        if (flags & ~3 or x2 > 255 or (x1, dx1) >= (x2, dx2) or (y1, dy1) >= (y2, dy2) or
                max(dx1, dx2) >= 1024 or max(dy1, dy2) >= 256):
            raise ValueError("Invalid chart anchor")
        self.next_object = "chart"

    def object(self, data, buttons):
        if self.next_object == "filter":
            buttons.object(data)
        elif self.next_object == "chart":
            if data != bytes.fromhex("150012000500") + pack("<H", self.objects) + bytes.fromhex("1160") + bytes(16):
                raise ActiveContentError("Unsupported binary chart object")
            self.chart_expected = True
            self.charts += 1
        else:
            raise ActiveContentError("Unexpected binary object")
        self.next_object = None

    def finish(self):
        if self.size != self.expected_size or self.objects != self.expected_objects:
            raise ValueError("Incomplete binary drawing group")


# Fixed-length chart layout, series, axes, labels and visual-format records.
# Series references (BRAI) are parsed separately.
CHART_RECORDS = {
    0x0014: 0, 0x0015: 0, 0x0083: 2, 0x0084: 2, 0x00A1: 34, 0x0033: 2, 0x0012: 2,
    0x1001: 2, 0x1002: 16, 0x1033: 0, 0x1034: 0, 0x1032: 4, 0x1007: 12, 0x100A: 16,
    0x1003: 12, 0x1006: 8, 0x1045: 2, 0x1044: 4, 0x1046: 2, 0x1041: 18, 0x104F: 20,
    0x101D: 18, 0x1020: 8, 0x1062: 18, 0x101E: 30, 0x1026: 2, 0x1021: 2, 0x101F: 42,
    0x104E: 2, 0x1035: 0, 0x1014: 20, 0x1017: 6, 0x1015: 20, 0x1025: 32, 0x1027: 6,
}


def read_chart(stream, references):
    depth = series = groups = 0
    sources = set()
    while header := stream.read(4):
        if len(header) != 4:
            break
        kind, size = unpack_from("<HH", header)
        if kind == 0x000A and not size and not depth and series and groups and {1, 2} <= sources:
            return
        if kind != 0x1051 and CHART_RECORDS.get(kind) != size:
            raise ActiveContentError("Unverified binary chart record")
        if size > 19 and kind == 0x1051:
            raise ValueError("Unexpected chart series reference")
        data = stream.read(size)
        if len(data) != size:
            break
        if kind == 0x1051:
            if size < 8 or data[0] > 3 or unpack_from("<H", data, 6)[0] != size - 8:
                raise ValueError("Invalid chart series reference")
            if not series or data[0] in sources:
                raise ValueError("Duplicate or misplaced chart source")
            if size == 8 and data[1] == 0 and data[0] in (0, 3):
                continue
            if (data[1] != 2 or size not in (15, 19) or
                    data[8] != (0x3A if size == 15 else 0x3B)):
                raise ExternalLinkError("Expected local chart source cells")
            check_tokens(data[8:], local_references=len(references))
            sources.add(data[0])
        elif kind == 0x1033:
            depth += 1
        elif kind == 0x1034:
            depth -= 1
        elif kind == 0x1003:
            if series and not {1, 2} <= sources:
                raise ValueError("Missing worksheet chart data")
            sources.clear()
            series += 1
        elif kind == 0x1017:
            groups += 1
        if not 0 <= depth <= 32 or series > 255:
            raise ValueError("Invalid chart structure")
    raise ValueError("Incomplete chart substream")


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
            return check_workbook(stream)


def check_workbook(stream):
    section = None
    shared = SharedFormulas()
    conditional_rules = 0
    local_sheet_count = None
    references = []
    filter_ranges = {}
    buttons = None
    drawing = None
    chart_counts = {}
    expected = {}
    seen = set()
    while header := stream.read(4):
        if len(header) != 4:
            raise ValueError("Incomplete BIFF header")
        kind, size = unpack_from("<HH", header)
        offset = stream.tell() - 4
        if size > 8224:
            raise ValueError("BIFF record exceeds size budget")
        if kind == size == 0 and section is None and seen == expected.keys() and seen:
            if any(stream.read()):
                raise ValueError("Unexpected data after workbook padding")
            break
        data = stream.read(size)
        if len(data) != size:
            raise ValueError("Incomplete BIFF record")
        if drawing is not None and drawing.chart_expected:
            if kind != 0x0809 or size != 16 or data[:4] != bytes.fromhex("00062000"):
                raise ValueError("Missing BIFF8 chart substream")
            read_chart(stream, references)
            drawing.chart_expected = False
            continue
        if drawing is not None and drawing.next_object and kind != 0x005D:
            raise ValueError("Missing worksheet drawing object")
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
                if offset not in expected:
                    raise ValueError("Unexpected worksheet address")
                seen.add(offset)
                sheet_index = expected[offset]
                area = filter_ranges.get(sheet_index)
                buttons = FilterButtons(area) if area is not None else None
        elif section is None:
            raise ValueError("Unexpected data outside a BIFF substream")
        elif kind == 0x000A and not size:
            if section == 5 and local_sheet_count is not None and local_sheet_count != len(expected):
                raise ValueError("Internal worksheet count does not match workbook")
            if buttons is not None and (buttons.count != buttons.width or buttons.filtered != bool(buttons.criteria)):
                raise ValueError("Incomplete filter header")
            if drawing is not None:
                drawing.finish()
            if section == 0x10:
                chart_counts[sheet_index] = drawing.charts if drawing else 0
            drawing = buttons = None
            if shared.groups:
                raise ValueError("Incomplete shared formula group")
            section = None
        elif kind == 0x0085 and section == 5 and size >= 8:  # BoundSheet8
            if data[5] != 0:
                raise ActiveContentError("Unsupported binary sheet type")
            address = unpack_from("<I", data)[0]
            if address in expected:
                raise ValueError("Duplicate worksheet address")
            expected[address] = len(expected)
        elif kind == 0x01AE and section == 5:  # SupBook (self-reference form)
            if local_sheet_count is not None or size != 4 or data[2:] != b"\x01\x04":
                raise ExternalLinkError("Expected a single internal workbook reference")
            local_sheet_count, = unpack_from("<H", data)
        elif kind == 0x0017 and section == 5:  # ExternSheet
            if references:
                raise ValueError("Duplicate worksheet reference table")
            references = local_sheet_references(data, local_sheet_count)
        elif kind == 0x0018 and section == 5:
            sheet, area, builtin = filter_name(data, references)
            if builtin:
                if sheet in filter_ranges:
                    raise ValueError("Duplicate filter range")
                filter_ranges[sheet] = area
            elif filter_ranges.get(sheet) != area:
                raise ValueError("Filter alias does not match its built-in range")
        elif kind == 0x009B and section == 0x10 and buttons is not None:
            if size or buttons.filtered or buttons.info:
                raise ValueError("Unexpected BIFF8 filter mode")
            buttons.filtered = True
        elif kind == 0x009E and section == 0x10 and buttons is not None:
            buttons.text_criterion(data)
        elif kind == 0x009D and section == 0x10 and buttons is not None:
            if buttons.info or data != pack("<H", buttons.width):
                raise ValueError("Invalid filter column count")
            buttons.info = True
        elif kind == 0x00EC and section == 0x10 and (drawing is not None or len(data) > 80):
            if drawing is None:
                drawing = WorksheetDrawing()
            drawing.fragment(data, buttons)
        elif kind == 0x005D and drawing is not None:
            drawing.object(data, buttons)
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
            shared.formula(data, len(references))
        elif kind == 0x04BC and section == 0x10:
            shared.definition(data, len(references))
        elif kind in (0x00EB, 0x00EC):
            check_empty_drawing(data, kind == 0x00EB)
        elif kind not in PASSIVE:
            raise ActiveContentError("Unverified binary worksheet record")
    if section is not None or not seen or seen != expected.keys():
        raise ValueError("Incomplete worksheet substreams")
    return [chart_counts[index] for index in range(len(expected))]
