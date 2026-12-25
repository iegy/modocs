"""Prepare a fresh Office profile with the matching bundled extension registration."""

from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory


def copy_bundled_extensions(source, destination):
    shutil.copytree(source / "bundled", destination / "bundled")
    shutil.copyfile(source / "buildid", destination / "buildid")


# Starting values of a private profile. MoDocs refuses files with macros, so the engine's macro notice
# only alarmed people whose files have none. Its own campaign notices do not belong in this window.
# Arabic text without a stated language was treated as Hindi and marked as misspelled.
SETTINGS = (
    ("/org.openoffice.Office.UI.Infobar/Enabled", "MacrosDisabled", "false"),
    ("/org.openoffice.Office.UI.Infobar/Enabled", "Donate", "false"),
    ("/org.openoffice.Office.UI.Infobar/Enabled", "GetInvolved", "false"),
    ("/org.openoffice.Office.UI.Infobar/Enabled", "WhatsNew", "false"),
    ("/org.openoffice.Office.Linguistic/General", "DefaultLocale_CTL", "ar-EG"),
)


def write_settings(profile):
    items = "".join(f'<item oor:path="{path}"><prop oor:name="{name}" oor:op="fuse"><value>{value}</value></prop></item>'
                    for path, name, value in SETTINGS)
    target = profile / "user" / "registrymodifications.xcu"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<oor:items xmlns:oor="http://openoffice.org/2001/registry" '
                      'xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
                      + items + "</oor:items>\n", encoding="utf-8")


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


def launch_office(program, session, pipe, ui_language):
    profile = prepare_profile(program, session)
    try:
        write_settings(profile)
    except OSError:
        pass  # the engine's own defaults still work
    return subprocess.Popen(
        [str(program / "soffice.exe"), "-env:UserInstallation=" + profile.as_uri(),
         "--nologo", "--nodefault", "--norestore", "--nofirststartwizard", "--language=" + ui_language,
         "--accept=pipe,name=" + pipe + ";urp;StarOffice.ServiceManager"],
        cwd=program, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
