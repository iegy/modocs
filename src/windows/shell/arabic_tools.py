"""Mo Arabic editing operations on the live UNO selection."""
from contextlib import contextmanager

HARAKAT = "ًٌٍَُِّْٰ"
CHARACTERS = HARAKAT + "أإآؤئءٱىة،؛؟«»٪٫٬"
REMOVE = str.maketrans("", "", HARAKAT)


def clear_marks(value):
    return value.translate(REMOVE)


def selection(doc):
    selected = doc.CurrentSelection
    if hasattr(selected, "getCount") and hasattr(selected, "getByIndex"):
        if selected.Count != 1:
            return None
        selected = selected.getByIndex(0)
    # A selected cell or shape is a whole object. Its XTextRange would replace
    # its contents. Require an actual editing range, never infer a caret.
    if not all(hasattr(selected, name) for name in ("getStart", "getEnd", "getText", "getString")):
        return None
    if hasattr(selected, "getCellAddress") or hasattr(selected, "getShapeType"):
        return None
    return selected


@contextmanager
def grouped(doc, label="Mo Arabic"):
    manager = doc.UndoManager
    manager.enterUndoContext(label)
    try:
        yield
    finally:
        manager.leaveUndoContext()


def same_range(left, right):
    if left is None or right is None or left.Text != right.Text:
        return False
    return (left.Text.compareRegionStarts(left.Start, right.Start) == 0 and
            left.Text.compareRegionEnds(left.End, right.End) == 0)


def clearable_runs(selected):
    # Writer enumerates text portions clipped to the selection, retaining run
    # formatting. Verify their complete correspondence before touching any run.
    if not hasattr(selected, "createEnumeration"):
        return None
    paragraphs, changes = [], []
    for paragraph in selected.createEnumeration():
        if not hasattr(paragraph, "createEnumeration"):
            return None
        pieces = []
        for portion in paragraph.createEnumeration():
            value = portion.String
            pieces.append(value)
            clean = clear_marks(value)
            if value != clean:
                if portion.TextPortionType != "Text":
                    return None
                changes.append((portion, clean))
        paragraphs.append("".join(pieces))
    if "\n".join(paragraphs) != selected.String.replace("\r\n", "\n"):
        return None
    return changes


def edit(doc, events, req):
    command = req["action"]
    if command in ("undo", "redo"):
        events.preview = None
        manager = doc.UndoManager
        possible = manager.isUndoPossible() if command == "undo" else manager.isRedoPossible()
        if possible:
            getattr(manager, command)()
        return {"state": "ok" if possible else "empty"}
    current = selection(doc)
    if current is None:
        return {"state": "context"}
    if command == "insert":
        char = req["character"]
        if len(char) != 1 or char not in CHARACTERS:
            raise ValueError("Unknown Arabic character")
        events.preview = None
        cursor = current.Text.createTextCursorByRange(current.End)
        with grouped(doc):
            current.Text.insertString(cursor, char, False)
        cursor.collapseToEnd()
        doc.CurrentController.select(cursor)
        return {"state": "ok"}
    if command == "preview":
        events.preview = None
        value = current.String
        if len(value) > 64000:
            return {"state": "limit"}
        clean = clear_marks(value)
        if value == clean:
            return {"state": "empty"}
        if clearable_runs(current) is None:
            return {"state": "context"}
        events.preview = (current, value)
        return {"state": "ok", "count": len(value) - len(clean), "sample": clean[:100]}
    if command == "clear":
        previous = getattr(events, "preview", None)
        events.preview = None
        if previous is None or not same_range(previous[0], current) or current.String != previous[1]:
            return {"state": "changed"}
        runs = clearable_runs(current)
        if runs is None:
            return {"state": "context"}
        with grouped(doc):
            for portion, clean in reversed(runs):
                portion.String = clean
        return {"state": "ok"}
    raise ValueError("Unknown Mo Arabic action")
