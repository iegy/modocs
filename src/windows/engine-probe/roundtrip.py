"""Drive the bundled LibreOffice process through a local UNO pipe."""

import argparse
from pathlib import Path
import re
import socket
import subprocess
import time
import uuid


DOC_TEXT = "Edited offline on Windows"
DOC_ARABIC = "تم تعديل هذا المستند دون إنترنت"
TABLE_TEXT = "Edited table entry"
SLIDE_TEXT = "Edited slide offline"
FILTERS = {
    "writer.docx": "Office Open XML Text",
    "calc.xlsx": "Calc MS Excel 2007 XML",
    "impress.pptx": "Impress MS PowerPoint 2007 XML",
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def prop(name, value):
    entry = uno.createUnoStruct("com.sun.star.beans.PropertyValue")
    entry.Name = name
    entry.Value = value
    return entry


def file_url(path):
    return uno.systemPathToFileUrl(str(path.resolve()))


def graphics(context, image):
    provider = context.ServiceManager.createInstanceWithContext(
        "com.sun.star.graphic.GraphicProvider", context
    )
    graphic = provider.queryGraphic((prop("URL", file_url(image)),))
    require(graphic is not None, "Could not load fixture image")
    return graphic


def doc_paragraphs(doc):
    paragraphs = doc.Text.createEnumeration()
    return paragraphs.nextElement(), paragraphs.nextElement()


def edit_writer(doc, graphic):
    english, arabic = doc_paragraphs(doc)
    english.String = DOC_TEXT
    arabic.String = DOC_ARABIC
    doc.TextTables.getByIndex(0).getCellByName("A1").String = TABLE_TEXT

    image = doc.createInstance("com.sun.star.text.TextGraphicObject")
    image.Graphic = graphic
    image.setSize(uno.createUnoStruct("com.sun.star.awt.Size", 1200, 1200))
    cursor = doc.Text.createTextCursor()
    cursor.gotoEnd(False)
    doc.Text.insertTextContent(cursor, image, False)


def check_writer(doc):
    english, arabic = doc_paragraphs(doc)
    table = doc.TextTables.getByIndex(0)
    require(english.String == DOC_TEXT and arabic.String == DOC_ARABIC, "DOCX text")
    require(table.getCellByName("A1").String == TABLE_TEXT, "DOCX table edit")
    require(table.getCellByName("B1").String == "Keep this cell", "DOCX unchanged cell")
    require(doc.GraphicObjects.getCount() == 2, "DOCX preserved and inserted graphics")


def edit_calc(doc, _graphic):
    sheet = doc.Sheets.getByIndex(0)
    cell = sheet.getCellRangeByName("C2")
    cell.Formula = "=A2*B2"
    cell.CharWeight = 150.0
    cell.CellBackColor = 0xFCE8B2
    doc.calculateAll()


def check_calc(doc):
    sheet = doc.Sheets.getByIndex(0)
    cell = sheet.getCellRangeByName("C2")
    require(cell.Formula == "=A2*B2" and cell.Value == 42, "XLSX formula/result")
    require(cell.CharWeight == 150 and cell.CellBackColor == 0xFCE8B2, "XLSX style")
    require(sheet.getCellRangeByName("A1").String == "Keep this sheet label", "XLSX label")


def edit_impress(doc, graphic):
    page = doc.DrawPages.getByIndex(0)
    page.getByIndex(0).String = SLIDE_TEXT
    image = doc.createInstance("com.sun.star.drawing.GraphicObjectShape")
    page.add(image)
    image.Graphic = graphic
    image.setPosition(uno.createUnoStruct("com.sun.star.awt.Point", 5000, 7600))
    image.setSize(uno.createUnoStruct("com.sun.star.awt.Size", 1200, 1200))


def check_impress(doc):
    page = doc.DrawPages.getByIndex(0)
    require(page.getByIndex(0).String == SLIDE_TEXT, "PPTX slide text")
    require(
        sum(page.getByIndex(i).getShapeType() == "com.sun.star.drawing.GraphicObjectShape"
            for i in range(page.getCount())) == 2,
        "PPTX preserved and inserted graphics",
    )


def open_doc(desktop, path):
    arguments = (
        prop("Hidden", True),
        prop("MacroExecutionMode", uno.getConstantByName(
            "com.sun.star.document.MacroExecMode.NEVER_EXECUTE"
        )),
        prop("UpdateDocMode", uno.getConstantByName(
            "com.sun.star.document.UpdateDocMode.NO_UPDATE"
        )),
    )
    component = desktop.loadComponentFromURL(file_url(path), "_blank", 0, arguments)
    require(component is not None, f"Open failed for {path.name}")
    return component


def check_network(address, expected):
    try:
        with socket.create_connection((address, 443), timeout=5):
            reachable = True
    except OSError as error:
        reachable = False
        winerror = getattr(error, "winerror", None)
        print(f"TCP egress probe failed with {type(error).__name__} {winerror}", flush=True)
        if expected == "blocked":
            require(winerror == 10013, "Expected the Windows firewall access-denied error")
    require(reachable == (expected == "allowed"), f"Expected TCP egress {expected}")
    print(f"TCP egress {expected} for the bundled Python executable", flush=True)


def report_package(pid):
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.GetPackageFullName.argtypes = (
        wintypes.HANDLE, ctypes.POINTER(wintypes.UINT), wintypes.LPWSTR,
    )
    handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        print(f"PID {pid} package identity unavailable, OpenProcess error {ctypes.get_last_error()}", flush=True)
        return
    try:
        length = wintypes.UINT()
        status = kernel.GetPackageFullName(handle, ctypes.byref(length), None)
        if status == 122:  # ERROR_INSUFFICIENT_BUFFER
            name = ctypes.create_unicode_buffer(length.value)
            status = kernel.GetPackageFullName(handle, ctypes.byref(length), name)
            if status == 0:
                print(f"PID {pid} package identity {name.value}", flush=True)
                return
        print(f"PID {pid} package identity query status {status}", flush=True)
    finally:
        kernel.CloseHandle(handle)


def run(args):
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    fixtures = args.fixtures.resolve()
    pipe = f"modocs_r02_{uuid.uuid4().hex}"
    profile = file_url(output.parent / ("profile-" + pipe))
    env = uno.getComponentContext()
    resolver = env.ServiceManager.createInstanceWithContext(
        "com.sun.star.bridge.UnoUrlResolver", env
    )
    exe = args.program / args.executable
    print(f"Starting {exe.name} in {args.program}", flush=True)
    connection = f"pipe,name={pipe};urp"
    process = subprocess.Popen([
        str(exe), f"-env:UserInstallation={profile}", "--headless", "--nodefault",
        "--norestore", "--nofirststartwizard",
        f"--accept={connection};StarOffice.ServiceManager",
    ], cwd=str(args.program))
    desktop = None
    try:
        if args.report_package:
            report_package(process.pid)
        from com.sun.star.connection import NoConnectException
        for _ in range(60):
            try:
                context = resolver.resolve(f"uno:{connection};StarOffice.ComponentContext")
                break
            except NoConnectException:
                status = process.poll()
                if status is not None and status != 0:
                    raise RuntimeError(f"{exe.name} exited before UNO opened (0x{status:08X})")
                time.sleep(0.5)
        else:
            raise RuntimeError(f"UNO pipe did not open, launcher status {process.poll()}")

        services = context.ServiceManager
        desktop = services.createInstanceWithContext("com.sun.star.frame.Desktop", context)
        configuration = services.createInstanceWithContext(
            "com.sun.star.configuration.ConfigurationProvider", context
        )
        product = configuration.createInstanceWithArguments(
            "com.sun.star.configuration.ConfigurationAccess",
            (prop("nodepath", "/org.openoffice.Setup/Product"),),
        )
        patch = product.ooSetupVersionAboutBox
        require(re.match(rf"^{re.escape(args.version)}(?:[.]|$)", patch), "UNO engine pin")
        print(f"{product.ooName} {patch} via app-local native process and UNO named pipe", flush=True)

        added_image = graphics(context, fixtures / "added.png")
        editors = (
            ("writer.docx", edit_writer, check_writer),
            ("calc.xlsx", edit_calc, check_calc),
            ("impress.pptx", edit_impress, check_impress),
        )
        for name, edit, check in editors:
            target = output / name
            doc = open_doc(desktop, fixtures / name)
            try:
                edit(doc, added_image)
                doc.storeAsURL(file_url(target), (prop("FilterName", FILTERS[name]),))
            finally:
                doc.close(True)
            reopened = open_doc(desktop, target)
            try:
                check(reopened)
            finally:
                reopened.close(True)
            print(f"{name}: opened, edited, saved and reopened successfully", flush=True)
    finally:
        try:
            if desktop is not None:
                desktop.terminate()
        finally:
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    probe = commands.add_parser("network")
    probe.add_argument("address")
    probe.add_argument("expected", choices=("allowed", "blocked"))
    roundtrip = commands.add_parser("roundtrip")
    roundtrip.add_argument("program", type=Path)
    roundtrip.add_argument("fixtures", type=Path)
    roundtrip.add_argument("output", type=Path)
    roundtrip.add_argument("--version", required=True)
    roundtrip.add_argument("--executable", choices=("soffice.exe", "soffice.bin"), default="soffice.exe")
    roundtrip.add_argument("--report-package", action="store_true")
    args = parser.parse_args()
    if args.command == "network":
        check_network(args.address, args.expected)
    else:
        global uno
        import uno
        run(args)


if __name__ == "__main__":
    main()
