"""Locate the real embedded Writer control. The Windows driver performs the hover."""
import json
import sys

import uno


def access_tree(window, depth=0):
    context = window.getAccessibleContext()
    yield context
    if depth < 7:
        for index in range(context.getAccessibleChildCount()):
            yield from access_tree(context.getAccessibleChild(index), depth + 1)


def locate(pipe, tab):
    local = uno.getComponentContext()
    resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
    office = resolver.resolve(f"uno:pipe,name={pipe};urp;StarOffice.ComponentContext")
    desktop = office.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", office)
    frame = desktop.findFrame(f"MoDocsTab{tab}", uno.getConstantByName("com.sun.star.frame.FrameSearchFlag.CHILDREN"))
    if frame is None:
        raise RuntimeError("Could not identify the embedded document frame")
    element = frame.LayoutManager.getElement("private:resource/toolbar/textobjectbar")
    if element is None:
        raise RuntimeError("The native formatting toolbar was not loaded")
    # The pinned VCL window peer exposes its underlying XAccessible through
    # this test property, as used by LibreOffice's own accessibility tests.
    toolbar = element.getRealInterface().getProperty("XAccessible")
    if toolbar is None:
        raise RuntimeError("The embedded formatting toolbar has no accessibility peer")
    found = []
    for node in access_tree(toolbar):
        try:
            name = node.getAccessibleName()
            help_text = node.getToolTipText() if hasattr(node, "getToolTipText") else ""
            if not name and not help_text:
                continue
            bounds = node.getBounds()
            point = node.getLocationOnScreen()
        except (AttributeError, RuntimeError):
            continue
        found.append(dict(name=name, help=help_text, x=point.X, y=point.Y, width=bounds.Width, height=bounds.Height))
    print(json.dumps(found))


if __name__ == "__main__":
    locate(sys.argv[1], int(sys.argv[2]))
