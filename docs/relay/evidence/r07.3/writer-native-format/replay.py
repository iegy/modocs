"""Replay the R07.3 Writer formatting bridge against an isolated headless UNO pipe."""
import sys
import time
from pathlib import Path
import uno
from com.sun.star.connection import NoConnectException
from xml.etree import ElementTree as XML
from zipfile import ZipFile
from editor import writer_format,prop
local=uno.getComponentContext()
resolver=local.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver',local)
for attempt in range(40):
    try:
        ctx=resolver.resolve('uno:pipe,name='+sys.argv[1]+';urp;StarOffice.ComponentContext')
        break
    except NoConnectException:
        time.sleep(0.1)
else:
    raise RuntimeError('Writer connection timed out')
service=lambda name: ctx.ServiceManager.createInstanceWithContext(name,ctx)
desktop=service('com.sun.star.frame.Desktop')
doc=desktop.loadComponentFromURL('private:factory/swriter','_blank',0,())
try:
    assert not doc.isReadonly()
    doc.Text.String='R07.3 bilingual formatting — نص تجريبي'
    selection=doc.CurrentController.ViewCursor
    selection.gotoStart(False); selection.gotoEnd(True)
    frame=doc.CurrentController.Frame
    transformer=service('com.sun.star.util.URLTransformer')
    helper=service('com.sun.star.frame.DispatchHelper')
    toolkit=service('com.sun.star.awt.Toolkit')
    def state():
        toolkit.reschedule(); toolkit.waitUntilAllIdlesDispatched()
        return writer_format(frame,transformer,None)['states']
    print(state(),flush=True)
    assert state()['bold']=={'enabled':True,'checked':False}
    assert writer_format(frame,transformer,helper,'bold')['dispatched']
    print(state(),flush=True)
    assert state()['bold']=={'enabled':True,'checked':True}
    assert selection.CharWeight==150 and selection.CharWeightComplex==150
    assert writer_format(frame,transformer,helper,'undo')['dispatched']
    assert state()['bold']['checked'] is False and state()['redo']['enabled']
    assert writer_format(frame,transformer,helper,'redo')['dispatched']
    assert state()['bold']['checked'] is True
    doc.storeToURL(Path(sys.argv[2]).as_uri(),(prop('FilterName','writer8'),))
finally:
    doc.setModified(False); doc.close(True); desktop.terminate()

with ZipFile(sys.argv[2]) as package:
    root=XML.fromstring(package.read("content.xml"))
ns={"style":"urn:oasis:names:tc:opendocument:xmlns:style:1.0",
    "fo":"urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"}
assert "R07.3 bilingual formatting — نص تجريبي" in "".join(root.itertext())
assert any(node.get("{"+ns["fo"]+"}font-weight")=="bold" and
           node.get("{"+ns["style"]+"}font-weight-complex")=="bold"
           for node in root.findall(".//style:text-properties",ns))
print("PASS verified native Writer state, Bold, Undo and Redo, with independent Latin and complex-script ODF style readback")
