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
