"""Prepare a fresh Office profile with the matching bundled extension registration."""

from pathlib import Path
import shutil
from tempfile import TemporaryDirectory


def copy_bundled_extensions(source, destination):
    shutil.copytree(source / "bundled", destination / "bundled")
    shutil.copyfile(source / "buildid", destination / "buildid")


def prepare_profile(program, session):
    profile = session / "profile"
    seed = Path(__file__).parent / "office-cache"
    try:
        if (seed / "version.ini").read_bytes() != (program / "version.ini").read_bytes():
            return profile
        # Publish the new profile only after the complete built-in cache was copied.
        with TemporaryDirectory(prefix="seed-", dir=session) as staging:
            staged_profile = Path(staging) / "profile"
            copy_bundled_extensions(seed, staged_profile / "user" / "extensions")
            staged_profile.rename(profile)
    except OSError:
        # An absent or unusable optional cache leaves LibreOffice to initialize privately.
        pass
    return profile
