"""Complete four native Writer command translations in the pinned Arabic registry."""

import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

COMMANDS = {
    ".uno:StartPara": {
        "Label": ("Start", "البداية"),
        "TooltipLabel": ("Align Start", "حاذِ إلى البداية"),
    },
    ".uno:EndPara": {
        "Label": ("End", "النهاية"),
        "TooltipLabel": ("Align End", "حاذِ إلى النهاية"),
    },
    ".uno:SetOutline": {
        "Label": ("Outline Format", "تنسيق المخطط التفصيلي"),
    },
    ".uno:StyleNewByExample": {
        "Label": ("New Style from Selection", "إنشاء طراز من التحديد"),
    },
}


def localize(path):
    catalog = path.read_bytes().decode("utf-8")
    component = re.compile(
        r'(<oor:component-data\b[^>]* oor:name="GenericCommands" '
        r'oor:package="org.openoffice.Office.UI">)(.*?)(</oor:component-data>)',
        re.DOTALL,
    )
    match = component.search(catalog)
    if not match:
        raise ValueError("The pinned Arabic command catalog is missing")
    commands = match[2]
    for command, properties in COMMANDS.items():
        pattern = re.compile(
            r'(<node oor:name="' + re.escape(command) + r'">)(.*?)(</node>)',
            re.DOTALL,
        )
        node = pattern.search(commands)
        if not node:
            raise ValueError(f"The Arabic catalog is missing {command}")
        body = node[2]
        for name, (english, arabic) in properties.items():
            tag = re.compile(
                r'(<prop oor:name="' + name
                + r'" oor:type="xs:string"><value xml:lang="ar">)([^<]*)(</value></prop>)'
            )
            value = tag.search(body)
            if not value:
                raise ValueError(f"The Arabic catalog is missing {command} {name}")
            if value[2] == escape(english):
                body = body[:value.start(2)] + escape(arabic) + body[value.end(2):]
            elif not re.search(r"[\u0621-\u064a]", value[2]):
                raise ValueError(f"The Arabic catalog contains an unexpected value for {command} {name}")
        commands = commands[:node.start(2)] + body + commands[node.end(2):]
    localized = catalog[:match.start(2)] + commands + catalog[match.end(2):]
    if localized != catalog:
        path.write_bytes(localized.encode("utf-8"))


if __name__ == "__main__":
    localize(Path(sys.argv[1]))
