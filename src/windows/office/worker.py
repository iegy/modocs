"""Private bundled-Python worker. stdin/stdout are inherited anonymous pipes."""
import ctypes
from ctypes import wintypes
import json
import os
import threading
from pathlib import Path
import subprocess
import sys
import time
import uuid


def contain_process_tree():
    # JOBOBJECT_EXTENDED_LIMIT_INFORMATION, Windows x64 SDK layout.
    class Basic(ctypes.Structure):
        _fields_ = [("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64),
                    ("flags", wintypes.DWORD), ("min_ws", ctypes.c_size_t), ("max_ws", ctypes.c_size_t),
                    ("processes", wintypes.DWORD), ("affinity", ctypes.c_size_t),
                    ("priority", wintypes.DWORD), ("scheduling", wintypes.DWORD)]

    class Limits(ctypes.Structure):
        _fields_ = [("basic", Basic), ("io", ctypes.c_uint64 * 6), ("process_memory", ctypes.c_size_t),
                    ("job_memory", ctypes.c_size_t), ("peak_process", ctypes.c_size_t), ("peak_job", ctypes.c_size_t)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
    kernel.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    job = kernel.CreateJobObjectW(None, None)
    limits = Limits()
    limits.basic.flags = 0x2000 | 0x200  # kill on last handle close, job commit limit
    limits.job_memory = 2 * 1024**3
    if not job or not kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
        raise ctypes.WinError(ctypes.get_last_error())
    if not kernel.AssignProcessToJobObject(job, wintypes.HANDLE(-1)):
        raise ctypes.WinError(ctypes.get_last_error())
    # A crashed controller cannot send cancellation while UNO is blocked.
    # Wait on its process object without polling or inheriting its handles.
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    parent = kernel.OpenProcess(0x100000, False, os.getppid())  # SYNCHRONIZE
    if not parent:
        raise ctypes.WinError(ctypes.get_last_error())
    kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)

    def watch_controller():
        kernel.WaitForSingleObject(parent, 0xffffffff)
        os._exit(1)  # closes the sole job handle and reaps the engine tree

    threading.Thread(target=watch_controller, daemon=True).start()


def main():
    contain_process_tree()
    import uno
    from com.sun.star.connection import NoConnectException

    program, profile = map(Path, sys.argv[1:])
    pipe = "modocs_" + uuid.uuid4().hex
    connection = "pipe,name=" + pipe + ";urp"
    process = subprocess.Popen([str(program / "soffice.exe"), "-env:UserInstallation=" + profile.as_uri(),
                                "--headless", "--norestore", "--nodefault", "--nofirststartwizard",
                                "--accept=" + connection + ";StarOffice.ServiceManager"],
                               cwd=program, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    local = uno.getComponentContext()
    resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
    deadline = time.monotonic() + 35
    while True:
        try:
            ctx = resolver.resolve("uno:" + connection + ";StarOffice.ComponentContext")
            break
        except NoConnectException:
            if time.monotonic() >= deadline or process.poll() not in (None, 0):
                raise RuntimeError("Local office unavailable")
            time.sleep(0.1)
    desktop = ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)

    def prop(name, value):
        item = uno.createUnoStruct("com.sun.star.beans.PropertyValue")
        item.Name, item.Value = name, value
        return item

    options = (prop("Hidden", True), prop("ReadOnly", True), prop("Silent", True),
               prop("MacroExecutionMode", uno.getConstantByName("com.sun.star.document.MacroExecMode.NEVER_EXECUTE")),
               prop("UpdateDocMode", uno.getConstantByName("com.sun.star.document.UpdateDocMode.NO_UPDATE")))
    filters = {".docx": "writer_pdf_Export", ".xlsx": "calc_pdf_Export", ".pptx": "impress_pdf_Export"}
    for line in sys.stdin.buffer:
        request = json.loads(line)
        if request["v"] != 1 or request["op"] != "export_pdf":
            raise ValueError("Unsupported protocol")
        source, stage = Path(request["source"]), Path(request["stage"])
        export_filter = filters[source.suffix.lower()]
        doc = desktop.loadComponentFromURL(source.as_uri(), "_blank", 0, options)
        if doc is None:
            raise ValueError("Document open failed")
        try:
            doc.storeToURL(stage.as_uri(), (prop("FilterName", export_filter), prop("Overwrite", False)))
        finally:
            doc.close(True)
        print('{"v":1,"ok":true}', flush=True)
    desktop.terminate()
    process.wait(timeout=2)


if __name__ == "__main__":
    main()
