"""Generate the package's bundled extension cache from a document-free profile."""

from pathlib import Path
import re
import shutil
import sys
from tempfile import TemporaryDirectory

from office_profile import copy_bundled_extensions


def drop_help(extensions):
    """Leave the extensions' own help pages out before anything is registered.

    MoDocs does not show them, and their registered copies have names too long for a Store package.
    Deleting only those copies makes the engine register everything again at each start, and that crashes
    it when a spreadsheet template opens at the same time.
    """
    for manifest in extensions.glob("*/META-INF/manifest.xml"):
        text = manifest.read_text(encoding="utf-8")
        kept = re.sub(r"[ \t]*<manifest:file-entry\b[^>]*application/vnd\.sun\.star\.help[^>]*/>[ \t]*\n?", "", text)
        if kept != text:
            manifest.write_text(kept, encoding="utf-8", newline="")
            shutil.rmtree(manifest.parent.parent / "help", ignore_errors=True)


def stage(program, output):
    from editor import Editor
    from worker import contain_process_tree
    contain_process_tree()
    drop_help(program.parent / "share" / "extensions")
    with TemporaryDirectory(prefix="modocs-office-seed-") as folder:
        session = Path(folder).resolve()
        engine = Editor(program, session)
        if not engine.desktop.terminate():
            raise RuntimeError("Empty Office profile vetoed shutdown")
        engine.office.wait(timeout=15)
        cache = session / "cache"
        copy_bundled_extensions(session / "profile" / "user" / "extensions", cache)
        # A relocatable extension cache may contain engine-relative URLs only.
        # Reject references to this profile or the build workspace in common path encodings.
        roots = (session, program.parent)
        paths = {value.lower().encode(encoding) for root in roots
                 for value in (str(root), root.as_posix(), root.as_uri())
                 for encoding in ("utf-8", "utf-16le", "utf-16be")}
        for file in cache.rglob("*"):
            if not file.is_file():
                continue
            data = file.read_bytes().lower()
            if any(path in data for path in paths):
                raise RuntimeError("Build path in bundled extension cache: " + file.name)
        shutil.copyfile(program / "version.ini", cache / "version.ini")
        shutil.copytree(cache, output)


if __name__ == "__main__":
    stage(Path(sys.argv[1]).resolve(), Path(sys.argv[2]))
