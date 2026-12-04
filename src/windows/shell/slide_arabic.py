"""Mo Arabic for a selected Impress text or notes shape."""
import unohelper
from com.sun.star.document import XUndoAction

from arabic_tools import CHARACTERS, HARAKAT, cell_range, clearable_runs, clear_marks, grouped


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
    events.slide_edit = (shape, text, events.generation)
    return {"state": "text", "text": text, "address": shape.Name or ""}


def direct_character_properties(cursor):
    names = tuple(prop.Name for prop in cursor.getPropertySetInfo().Properties
                  if prop.Name.startswith("Char") and not prop.Attributes & 16)
    return tuple((name, cursor.getPropertyValue(name)) for name, state in
                 zip(names, cursor.getPropertyStates(names)) if state.value == "DIRECT_VALUE")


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


def add_notes(doc, text, title):
    page = doc.CurrentController.CurrentPage
    notes = notes_shape(page)
    if notes is None or notes.String or not text.strip() or len(text) > 4096:
        raise ValueError("Expected an empty notes placeholder and bounded note text")
    notes_page = page.getNotesPage()
    position, size, style = notes.Position, notes.Size, notes.Style
    replacement = doc.createInstance("com.sun.star.presentation.NotesShape")
    # The draw layer records shape insertion and removal in the native undo
    # history. Direct writes to the notes text do not create a native entry.
    with grouped(doc, title):
        notes_page.add(replacement)
        try:
            replacement.Position = position
            replacement.Size = size
            replacement.Style = style
            replacement.String = text
            notes_page.remove(notes)
        except Exception:
            notes_page.remove(replacement)
            raise
    return {}


def edit_slide_text(doc, events, req):
    shape = selected_shape(doc)
    stored = getattr(events, "slide_edit", None)
    if shape is None or stored is None:
        return {"state": "context"}
    before = shape.String
    if stored != (shape, before, events.generation):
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
    except ValueError:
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
    entry.redo()
    try:
        doc.UndoManager.addUndoAction(entry)
    except Exception:
        entry.undo()
        raise
    events.slide_edit = None
    return {"state": "ok"}
