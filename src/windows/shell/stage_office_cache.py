"""Generate the package's bundled extension cache from a document-free profile."""

from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

from editor import Editor
from office_profile import copy_bundled_extensions
from worker import contain_process_tree


def stage(program, output):
    contain_process_tree()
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
