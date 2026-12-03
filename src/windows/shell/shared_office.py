"""Own a single private Office process tree; document controllers own its frames."""
import json
from pathlib import Path
import subprocess
import sys
import uuid

from office_profile import prepare_profile
from worker import contain_process_tree


def main():
    contain_process_tree()
    program, session = map(Path, sys.argv[1:])
    pipe = "modocs_edit_" + uuid.uuid4().hex
    address = "pipe,name=" + pipe + ";urp"
    launcher = None
    for line in sys.stdin.buffer:
        try:
            request = json.loads(line)
            if request["cmd"] == "shared_start":
                if launcher is None:
                    profile = prepare_profile(program, session)
                    launcher = subprocess.Popen(
                        [str(program / "soffice.exe"), "-env:UserInstallation=" + profile.as_uri(),
                         "--nologo", "--nodefault", "--norestore", "--nofirststartwizard",
                         "--language=" + request["ui_language"],
                         "--accept=" + address + ";StarOffice.ServiceManager"],
                        cwd=program, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                result = {"pipe": pipe}
            elif request["cmd"] in ("release_frame", "shared_health"):
                # Normal opens never import UNO in the service supervisor.
                import uno
                context = uno.getComponentContext()
                resolver = context.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", context)
                remote = resolver.resolve("uno:" + address + ";StarOffice.ComponentContext")
                desktop = remote.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", remote)
                frames = desktop.getFrames()
                if request["cmd"] == "release_frame":
                    name = "MoDocsTab" + str(int(request["tab"]))
                    for index in range(frames.getCount()):
                        frame = frames.getByIndex(index)
                        if frame.getName() == name:
                            frame.dispose()
                            break
                result = {}
            else:
                raise ValueError("Unknown operation")
            print(json.dumps(dict(ok=True, **result)), flush=True)
        except Exception as exc:
            print(json.dumps(dict(ok=False, error=type(exc).__name__)), flush=True)
    # EOF closes the sole kill-on-close job handle, including on shell failure.


if __name__ == "__main__":
    main()
