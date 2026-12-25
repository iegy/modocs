"""Build the searchable bilingual manual from help_topics.py and the tools' own declarations.

    python tools/gen_help.py website/help.html          write the page
    python tools/gen_help.py --check website/help.html  fail when the page is out of date
"""
import html
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src/tools"), str(ROOT / "tools")]
from help_topics import TOPICS  # noqa: E402


def both(en, ar):
    return f'<span lang="en">{html.escape(en)}</span><span lang="ar">{html.escape(ar)}</span>'


def declared():
    """Tool names and hints, read from the source so no tool library is needed."""
    import ast
    found = []
    for file in sorted((ROOT / "src/tools").glob("*.py")):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "op" and len(node.args) >= 5:
                values = [a.value for a in node.args[:5] if isinstance(a, ast.Constant)]
                if len(values) == 5:
                    found.append(values)
    return found


def categories():
    source = (ROOT / "src/tools/toolkit.py").read_text(encoding="utf-8")
    order = re.findall(r'"(\w+)"', re.search(r"ORDER = \[(.*?)\]", source)[1])
    names = dict((k, (en, ar)) for k, en, ar in re.findall(r'"(\w+)": \("([^"]+)", "([^"]+)"\)', source))
    return [(k, *names[k]) for k in order]


def page():
    parts, index = [], []
    for key, en, ar, steps_en, steps_ar in TOPICS:
        assert len(steps_en) == len(steps_ar), key
        index.append(f'<a href="#{key}">{both(en, ar)}</a>')
        parts.append(f'<section class="card topic" id="{key}"><h2>{both(en, ar)}</h2><ol>' + "".join(f"<li>{both(e, a)}</li>" for e, a in zip(steps_en, steps_ar)) + "</ol></section>")
    tools = declared()
    for key, en, ar in categories():
        rows = [t for t in tools if t[0].split(".")[0] == key]
        if not rows:
            continue
        index.append(f'<a href="#tools-{key}">{both(en, ar)}</a>')
        parts.append(f'<section class="card topic" id="tools-{key}"><h2>{both(en, ar)}</h2><dl>' + "".join(f"<div><dt>{both(t[1], t[2])}</dt><dd>{both(t[3], t[4])}</dd></div>" for t in rows) + "</dl></section>")
    return TEMPLATE.replace("%INDEX%", "".join(index)).replace("%BODY%", "\n".join(parts))


TEMPLATE = """<!doctype html>
<html lang="en" dir="ltr">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MoDocs help — مساعدة MoDocs</title>
<meta name="description" content="Bilingual MoDocs manual: documents, PDF, conversion, OCR, vault, automation and local transfer.">
<style>
:root{--ink:#15243B;--bg:#E9EDF3;--card:#fff;--accent:#2B66B5;--line:#CBD3DF;--soft:#53627A}
@media(prefers-color-scheme:dark){:root{--ink:#F1F4F8;--bg:#0F1A2B;--card:#1B2B45;--accent:#8DBBF2;--line:#33455F;--soft:#B4C0D2}}
*{box-sizing:border-box}html{scroll-behavior:smooth}@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.75 "Segoe UI",Tahoma,system-ui,sans-serif}
html[lang=en] [lang=ar],html[lang=ar] [lang=en]{display:none}
header{position:sticky;top:0;background:var(--card);border-bottom:1px solid var(--line);padding:.7rem 1rem;z-index:2}
.bar{max-width:1080px;margin:auto;display:flex;flex-wrap:wrap;gap:.7rem;align-items:center}
.bar strong{font-size:1.15rem;margin-inline-end:auto}
input,button{font:inherit;color:inherit;background:var(--bg);border:1px solid var(--line);border-radius:7px;padding:.45rem .8rem}
input{flex:1 1 15rem;min-width:0}button{cursor:pointer}
a{color:var(--accent)}:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.page{max-width:1080px;margin:auto;padding:1.2rem 1rem 4rem;display:grid;grid-template-columns:15rem minmax(0,1fr);gap:1.6rem}
nav{position:sticky;top:5.2rem;align-self:start;display:grid;gap:.15rem;max-height:calc(100vh - 6.5rem);overflow:auto}
nav a{text-decoration:none;padding:.25rem .6rem;border-radius:6px}nav a:hover{background:var(--card)}
.topic{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:1.1rem 1.4rem;margin:0 0 1rem;scroll-margin-top:6rem}
h2{margin:.1rem 0 .6rem;font-size:1.3rem}ol{margin:0;padding-inline-start:1.4rem}li{margin:.35rem 0}
dl{margin:0;display:grid;gap:.75rem}dt{font-weight:600}dd{margin:0;color:var(--soft)}
#none{display:none}
@media(max-width:760px){.page{grid-template-columns:1fr}nav{position:static;max-height:none;grid-template-columns:1fr 1fr}header{position:static}}
</style>
</head>
<body>
<header><div class="bar"><strong><span lang="en">MoDocs help</span><span lang="ar">مساعدة MoDocs</span></strong>
<input id="q" type="search" aria-label="Search / بحث" placeholder="Search"><button id="lang" type="button">العربية</button></div></header>
<div class="page"><nav aria-label="Topics / الموضوعات">%INDEX%</nav><main>
%BODY%
<p id="none"><span lang="en">Nothing matches. Try one shorter word.</span><span lang="ar">لا توجد نتائج. جرّب كلمة واحدة أقصر.</span></p>
<p><a href="https://iegy.net">Mohammed Hussein | iegy.net</a> · <a href="mailto:info@iegy.net">info@iegy.net</a></p>
</main></div>
<script>
(function(){var root=document.documentElement,q=document.getElementById('q'),b=document.getElementById('lang'),ar=/help-ar\\.html$/.test(location.pathname)||/(^|[?&#])ar\\b/.test(location.search+location.hash)||(!/help-en\\.html$/.test(location.pathname)&&!/(^|[?&#])en\\b/.test(location.search)&&/^ar/i.test(navigator.language));
function fold(s){return s.toLowerCase().replace(/[\\u064b-\\u0652\\u0640]/g,'').replace(/[أإآ]/g,'ا').replace(/ة/g,'ه').replace(/ى/g,'ي')}
function show(){root.lang=ar?'ar':'en';root.dir=ar?'rtl':'ltr';b.textContent=ar?'English':'العربية';q.placeholder=ar?'ابحث في المساعدة':'Search the help'}
function find(){var words=fold(q.value).split(/\\s+/).filter(Boolean),any=false;
document.querySelectorAll('.topic').forEach(function(t){var title=fold(t.querySelector('h2').textContent),rows=t.querySelectorAll('dl>div'),hit=false;
if(rows.length){rows.forEach(function(r){var ok=words.every(function(w){return (title+' '+fold(r.textContent)).indexOf(w)>=0});r.hidden=!ok;hit=hit||ok})}
else hit=words.every(function(w){return fold(t.textContent).indexOf(w)>=0});t.hidden=!hit;any=any||hit});
document.getElementById('none').style.display=any?'none':'block'}
b.onclick=function(){ar=!ar;show()};q.oninput=find;show()})();
</script>
</body>
</html>
"""


def main():
    check = "--check" in sys.argv
    target = Path([a for a in sys.argv[1:] if a != "--check"][0])
    text = page()
    if check:
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            raise SystemExit(f"{target} is out of date. Run: python tools/gen_help.py {target}")
    else:
        target.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
