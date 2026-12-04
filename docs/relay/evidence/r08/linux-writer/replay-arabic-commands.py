import uno

host = uno.getComponentContext()
resolver = host.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", host)
context = resolver.resolve("uno:pipe,name=modocs_writer_ar;urp;StarOffice.ComponentContext")
manager = context.ServiceManager
commands = manager.createInstanceWithContext("com.sun.star.frame.UICommandDescription", context)
writer = commands.getByName("com.sun.star.text.TextDocument")
for command, label, tooltip in (
    (".uno:StartPara", "البداية", "حاذِ إلى البداية"),
    (".uno:EndPara", "النهاية", "حاذِ إلى النهاية"),
    (".uno:SetOutline", "تنسيق المخطط التفصيلي", "جدد نسَق المخطط"),
    (".uno:StyleNewByExample", "إنشاء طراز من التحديد", None),
):
    fields = {field.Name: field.Value for field in writer.getByName(command)}
    assert fields["Name"] == label, fields
    if tooltip:
        assert fields["TooltipLabel"] == tooltip, fields
    print("PASS", command, fields["Label"], fields["TooltipLabel"] or "[label fallback]")
