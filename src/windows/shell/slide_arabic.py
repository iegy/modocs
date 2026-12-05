"""Mo Arabic for a selected Impress text or notes shape."""
import unohelper
from com.sun.star.document import XUndoAction
from com.sun.star.util import XCloseListener

from editor_trace import trace
from arabic_tools import CHARACTERS, HARAKAT, cell_range, clearable_runs, clear_marks


def selected_shape(doc):
    shape = doc.CurrentSelection
    if hasattr(shape, "getByIndex"):
        if shape.Count != 1:
            return None
        shape = shape.getByIndex(0)
    if not hasattr(shape, "getShapeType") or shape.getShapeType() not in {
            "com.sun.star.drawing.TextShape", "com.sun.star.presentation.TitleTextShape",
            "com.sun.star.presentation.SubtitleShape", "com.sun.star.presentation.OutlinerShape",
            "com.sun.star.presentation.NotesShape"}:
        return None
    return shape


def shape_address(shape):
    # ZOrder is local to a group or page. Include every containing group,
    # and distinguish the slide, its notes page and master pages.
    path = []
    while hasattr(shape, "getShapeType"):
        path.append(shape.ZOrder)
        shape = shape.getParent()
    if shape is None:
        return None
    return (shape.ImplementationName, shape.Number, shape.LinkDisplayName, tuple(path))


def prepare_slide_text(doc, events):
    events.slide_edit = None
    events.preview = None
    shape = selected_shape(doc)
    if shape is None:
        return {"state": "context"}
    text = shape.String
    if len(text.encode("utf-16-le")) > 65534:
        return {"state": "limit"}
    if clearable_runs(shape, plain_only=True) is None:
        return {"state": "context"}
    address = shape_address(shape)
    if address is None:
        return {"state": "context"}
    events.slide_edit = (address, text, events.generation)
    return {"state": "text", "text": text, "address": shape.Name or ""}


def direct_character_properties(cursor):
    names = tuple(prop.Name for prop in cursor.getPropertySetInfo().Properties
                  if prop.Name.startswith("Char") and not prop.Attributes & 16)
    return tuple((name, cursor.getPropertyValue(name)) for name, state in
                 zip(names, cursor.getPropertyStates(names)) if state.value == "DIRECT_VALUE")


class SlideHistoryCloseListener(unohelper.Base, XCloseListener):
    def queryClosing(self, event, ownership):
        pass

    def notifyClosing(self, event):
        # All close vetoes have passed. Release the controller's undo actions
        # while their native shapes and the document undo manager are alive.
        trace("slide-history-close-enter")
        event.Source.UndoManager.clear()
        trace("slide-history-close-return")

    def disposing(self, event):
        pass


class SlideTextUndo(unohelper.Base, XUndoAction):
    """Store character deltas because UNO shape text writes have no native undo entry."""

    def __init__(self, shape, before, after, characters, removing):
        self.shape = shape
        self.before = before
        self.after = after
        self.characters = characters
        self.removing = removing

    @property
    def Title(self):
        return "Mo Arabic"

    def change(self, expected, remove):
        if self.shape.String != expected:
            raise ValueError("Slide text changed since the undo operation was recorded")
        characters = reversed(self.characters) if remove else self.characters
        completed = []
        try:
            for character in characters:
                self.replace(character, remove)
                completed.append(character)
        except Exception:
            for character in reversed(completed):
                self.replace(character, not remove)
            raise

    def replace(self, edit, remove):
        offset, character, properties = edit
        encoded = self.shape.String.encode("utf-16-le")
        cursor = cell_range(self.shape, offset, offset + int(remove), encoded)
        if remove and cursor.String != character:
            raise ValueError("Slide text selection changed")
        self.shape.insertString(cursor, "" if remove else character, remove)
        if not remove and properties:
            restored = cell_range(self.shape, offset, offset + 1, self.shape.String.encode("utf-16-le"))
            try:
                names, values = zip(*properties)
                restored.setPropertyValues(names, values)
            except Exception:
                self.shape.insertString(restored, "", True)
                raise

    def undo(self):
        self.change(self.after, not self.removing)

    def redo(self):
        self.change(self.before, self.removing)


def notes_shape(page):
    if not hasattr(page, "getNotesPage"):
        return None
    shapes = [shape for shape in page.getNotesPage()
              if shape.getShapeType() == "com.sun.star.presentation.NotesShape"]
    return shapes[0] if len(shapes) == 1 else None


def copy_notes_format(source, target):
    # Keep template overrides as well as the inherited notes style. Text is
    # initially blank, so its single insertion point supplies the run format.
    metadata = {"Name", "Title", "Description", "Decorative", "Visible", "Printable",
                "RotateAngle", "MoveProtect", "SizeProtect", "LayerName", "IsPlaceholderDependent"}
    original_text, inserted = source.createTextCursor(), target.createTextCursor()
    inserted.gotoEnd(True)
    for original, copy, prefixes in ((source, target, ("Fill", "Line", "Shadow", "Text", "Char", "Para")),
                                     (original_text, inserted, ("Char", "Para"))):
        names = tuple(p.Name for p in original.PropertySetInfo.Properties
                      if not p.Attributes & 16 and (p.Name in metadata or p.Name.startswith(prefixes)))
        direct = tuple(name for name, state in zip(names, original.getPropertyStates(names))
                       if state.value == "DIRECT_VALUE")
        changes = [(name, value) for name, value, current in
                   zip(direct, original.getPropertyValues(direct), copy.getPropertyValues(direct))
                   if value is not None and value != current]
        if changes:
            properties, values = zip(*changes)
            copy.setPropertyValues(properties, values)
    # The PPTX notes exporter omits inherited complex-script and Asian faces
    # from the run. Preserve the source faces when publishing the new text.
    faces = ("CharFontNameComplex", "CharFontNameAsian")
    inserted.setPropertyValues(faces, original_text.getPropertyValues(faces))


def edit_slide_text(doc, events, req):
    shape = selected_shape(doc)
    stored = getattr(events, "slide_edit", None)
    if shape is None or stored is None:
        trace("slide-edit-context", action=req["action"], selected=shape is not None, prepared=stored is not None)
        return {"state": "context"}
    before = shape.String
    address = shape_address(shape)
    if stored != (address, before, events.generation):
        trace("slide-edit-stale", action=req["action"], same_shape=stored[0] == address,
              same_text=stored[1] == before, prepared_generation=stored[2], generation=events.generation)
        events.slide_edit = None
        return {"state": "changed"}
    action = req["action"]
    previous = getattr(events, "preview", None)
    events.preview = None
    if action == "slide_clear":
        if previous is None:
            return {"state": "changed"}
        start, end = previous
    else:
        start, end = req["start"], req["end"]
    encoded = before.encode("utf-16-le")
    if not 0 <= start <= end <= len(encoded) // 2:
        return {"state": "changed"}
    try:
        selected = cell_range(shape, start, end, encoded).String
    except ValueError as exc:
        trace("slide-edit-offset", action=action, start=start, end=end, units=len(encoded)//2,
              reason=type(exc).__name__, prefix_mismatch=str(exc) == "Cell cursor position changed")
        return {"state": "changed"}
    if action == "slide_insert":
        character = req["character"]
        if len(character) != 1 or character not in CHARACTERS or start != end:
            return {"state": "context"}
        if len(encoded) >= 65534:
            return {"state": "limit"}
        updated = character
        characters = [(start, character, ())]
    else:
        updated = clear_marks(selected)
        count = len(selected) - len(updated)
        if not count:
            return {"state": "empty"}
        if count > 128:
            return {"state": "limit"}
        if action == "slide_preview":
            events.preview = (start, end)
            return {"state": "ok", "sample": updated[:100], "count": count}
        if action != "slide_clear":
            raise ValueError("Unknown slide text operation")
        characters, offset = [], start
        for character in selected:
            if character in HARAKAT:
                cursor = cell_range(shape, offset, offset + 1, encoded)
                characters.append((offset, character, direct_character_properties(cursor)))
            offset += len(character.encode("utf-16-le")) // 2
    after = (encoded[:start * 2] + updated.encode("utf-16-le") + encoded[end * 2:]).decode("utf-16-le")
    entry = SlideTextUndo(shape, before, after, characters, action == "slide_clear")
    if not getattr(events, "slide_history_listener", None):
        listener = SlideHistoryCloseListener()
        doc.addCloseListener(listener)
        events.slide_history_listener = listener
    entry.redo()
    try:
        doc.UndoManager.addUndoAction(entry)
    except Exception:
        entry.undo()
        raise
    doc.setModified(True)
    events.slide_edit = None
    return {"state": "ok"}
