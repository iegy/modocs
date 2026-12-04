"""Sort whole records and retain the header of Calc's worksheet filter range."""
import uno

from arabic_tools import grouped


def table_selection(doc):
    selected = doc.CurrentSelection
    if not hasattr(selected, "getRangeAddress"):
        return None
    sheet = doc.CurrentController.ActiveSheet
    address = selected.RangeAddress
    if sheet.isProtected() or address.Sheet != sheet.RangeAddress.Sheet:
        return None
    databases = doc.getPropertyValue("UnnamedDatabaseRanges")
    existing = databases.getByTable(address.Sheet) if databases.hasByTable(address.Sheet) else None
    current = existing.DataArea if existing is not None and existing.AutoFilter else None
    if current is not None:
        inside = (current.StartColumn <= address.StartColumn <= address.EndColumn <= current.EndColumn and
                  current.StartRow <= address.StartRow <= address.EndRow <= current.EndRow)
        if not inside:
            return None
        return sheet, databases, existing, current, address.StartColumn - current.StartColumn
    if address.StartRow == address.EndRow:
        return None
    region = sheet.createCursorByRange(selected)
    region.collapseToCurrentRegion()
    bounds = region.RangeAddress
    if address.StartColumn > bounds.StartColumn or address.EndColumn < bounds.EndColumn:
        return None
    return sheet, databases, None, address, 0


def table_states(selection):
    enabled = selection is not None
    return {
        "autofilter": {"enabled": enabled, "checked": enabled and selection[2] is not None},
        "sort_ascending": {"enabled": enabled, "checked": None},
        "sort_descending": {"enabled": enabled, "checked": None},
    }


def edit_table(doc, selection, action):
    if selection is None:
        return {"dispatched": False}
    sheet, databases, existing, address, column = selection
    area = sheet.getCellRangeByPosition(address.StartColumn, address.StartRow, address.EndColumn, address.EndRow)
    if action == "autofilter":
        with grouped(doc, "AutoFilter"):
            if existing is None:
                databases.setByTable(address)
                db = databases.getByTable(address.Sheet)
                db.ContainsHeader = True
                db.AutoFilter = True
            else:
                area.filter(area.createFilterDescriptor(True))
                existing.AutoFilter = False
    else:
        field = uno.createUnoStruct("com.sun.star.table.TableSortField")
        field.Field = column
        field.IsAscending = action == "sort_ascending"
        descriptor = area.createSortDescriptor()
        for option in descriptor:
            if option.Name == "ContainsHeader":
                option.Value = True
            elif option.Name == "IsSortColumns":
                option.Value = False
            elif option.Name == "BindFormatsToContent":
                option.Value = True
            elif option.Name == "CopyOutputData":
                option.Value = False
            elif option.Name == "SortFields":
                option.Value = uno.Any("[]com.sun.star.table.TableSortField", (field,))
        area.sort(descriptor)
    return {"dispatched": True}


def selected_data(doc, extension):
    selected = doc.CurrentSelection
    if extension not in (".xlsx", ".ods", ".xls") or not hasattr(selected, "getRangeAddress"):
        return None
    area = selected.RangeAddress
    if (selected.Spreadsheet.isProtected() or area.StartColumn == area.EndColumn or
            area.StartRow == area.EndRow):
        return None
    # Avoid turning unused whole-column or whole-sheet selections into chart data.
    used = selected.Spreadsheet.createCursor()
    used.gotoEndOfUsedArea(False)
    if area.EndRow > used.RangeAddress.EndRow or area.EndColumn > used.RangeAddress.EndColumn:
        return None
    return selected


def available_name(collection, base):
    existing = set(collection.ElementNames)
    number = 1
    while f"{base} {number}" in existing:
        number += 1
    return f"{base} {number}"


def pivot_source(doc, selected):
    if selected is None or doc.isProtected():
        return False
    area = selected.RangeAddress
    if area.EndColumn != area.StartColumn + 1:
        return False
    first = selected.getCellByPosition(0, 0).String.strip()
    second = selected.getCellByPosition(1, 0).String.strip()
    return bool(first and second and first.casefold() != second.casefold())


def insert_sum_pivot(doc, selected, label, sheet_label):
    if not pivot_source(doc, selected):
        return {"dispatched": False}
    descriptor = selected.Spreadsheet.getDataPilotTables().createDataPilotDescriptor()
    descriptor.setSourceRange(selected.RangeAddress)
    fields = descriptor.getDataPilotFields()
    fields.getByIndex(0).Orientation = uno.Enum("com.sun.star.sheet.DataPilotFieldOrientation", "ROW")
    value = fields.getByIndex(1)
    value.Orientation = uno.Enum("com.sun.star.sheet.DataPilotFieldOrientation", "DATA")
    value.Function = uno.Enum("com.sun.star.sheet.GeneralFunction", "SUM")
    name = available_name(doc.Sheets, sheet_label)
    with grouped(doc, label):
        doc.Sheets.insertNewByName(name, doc.Sheets.Count)
        try:
            summary = doc.Sheets.getByName(name)
            tables = summary.getDataPilotTables()
            tables.insertNewByName(name, summary.getCellByPosition(0, 0).CellAddress, descriptor)
        except Exception:
            doc.Sheets.removeByName(name)
            raise
    doc.CurrentController.ActiveSheet = summary
    return {"dispatched": True}


def insert_column_chart(doc, selected, label):
    if selected is None:
        return {"dispatched": False}
    charts = selected.Spreadsheet.Charts
    box = uno.createUnoStruct("com.sun.star.awt.Rectangle")
    box.X = selected.Position.X + selected.Size.Width
    box.Y = selected.Position.Y
    box.Width, box.Height = 12000, 7000
    with grouped(doc, label):
        charts.addNewByName(available_name(charts, "Chart"), box, (selected.RangeAddress,), True, True)
    return {"dispatched": True}
