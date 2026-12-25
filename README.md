# MoDocs — Open. Edit. Create. / افتح. عدّل. أنشئ.

**English** | [العربية](#العربية)

MoDocs is a free, open-source document workspace for Windows that works offline.
No ads, no account, no tracking. Arabic and English are equal: the whole
interface switches direction, and every tool handles Arabic text.

> **Status: preview for testing.** The Windows application builds and is tested on
> Windows Server in CI. Acceptance on real Windows 10 and 11 PCs is still open, the
> packages are not code-signed, and there is no Android or Microsoft Store release.
> [Exact status](docs/PROJECT-STATUS.md) · [Formats](docs/relay/FORMAT-MATRIX.md)

## What it does

- **Documents**: Word, Excel, PowerPoint and OpenDocument files, edited inside tabs by an embedded LibreOffice engine. The original is never overwritten.
- **PDF**: read, search, print chosen pages, move and delete pages, highlight, write, fill forms, edit lines of text, sign, compare, and black out text for good.
- **TMO**: open, convert, lock and write [TMO](https://github.com/iegy/tmo) documents, with TMO Studio inside a tab.
- **Mo Tools**: 42 tools for PDF, conversion, pictures, Arabic and English text recognition, archives, privacy and damaged files. Drop files in and only the tools that suit them appear.
- **Mo Automation, Mo Vault, Time Machine, Smart Compare** and **Mo Drop — Powered by Jisr** for repeated work, private files, earlier versions, changes and phone transfer.

The [manual](website/help.html) is bilingual, searchable and included in the app (F1).

## Build

Packages are built by [`windows-tools.yml`](.github/workflows/windows-tools.yml) and
[`windows-shell.yml`](.github/workflows/windows-shell.yml). On Windows x64 with
PowerShell 7, Python 3.13, Rust, 7-Zip and Inno Setup 6:

```powershell
./src/windows/shell/build.ps1 -Work C:\modocs-build
./src/windows/shell/package.ps1 -Work C:\modocs-build
```

- Owner: **Mohammed Hussein | [iegy.net](https://iegy.net)** — info@iegy.net
- Licence: MPL-2.0 for original code. [Third-party components](THIRD-PARTY-LICENSES.md) keep theirs.
- [Security](SECURITY.md) · [Privacy](docs/PRIVACY.md)

## العربية

MoDocs مساحة عمل مستندات مجانية ومفتوحة المصدر لويندوز، تعمل دون اتصال بالإنترنت.
بلا إعلانات ولا حساب ولا تتبّع. العربية والإنجليزية متساويتان: الواجهة كلها تغيّر
اتجاهها، وكل أداة تتعامل مع النص العربي.

> **الحالة: نسخة تجريبية للاختبار.** تطبيق ويندوز يُبنى ويُختبر آليًا على Windows Server.
> القبول على أجهزة ويندوز 10 و11 حقيقية لم يكتمل، والحزم غير موقّعة رقميًا، ولا يوجد
> إصدار لأندرويد أو متجر مايكروسوفت. [الحالة بالتفصيل](docs/PROJECT-STATUS.md)

- **المستندات**: وورد وإكسل وباوربوينت وOpenDocument داخل تبويبات بمحرك LibreOffice مدمج، دون الكتابة فوق الأصل.
- **PDF**: قراءة وبحث وطباعة صفحات محددة، وترتيب الصفحات والتظليل والكتابة والنماذج وتعديل النص والتوقيع والمقارنة والطمس النهائي.
- **TMO**: فتح مستندات [TMO](https://github.com/iegy/tmo) وتحويلها وقفلها وكتابتها، مع TMO Studio داخل تبويب.
- **أدوات مو**: ‏42 أداة لملفات PDF والتحويل والصور والتعرف على النص العربي والإنجليزي والأرشيف والخصوصية والملفات التالفة. اسحب ملفاتك لتظهر الأدوات المناسبة لها فقط.
- **أتمتة مو، وخزنة مو، وآلة الزمن، والمقارنة الذكية، ومو دروب — مدعوم من «جسر»**.

[الدليل](website/help.html) بالعربية والإنجليزية وقابل للبحث وموجود داخل البرنامج (F1).

- المالك: **Mohammed Hussein | [iegy.net](https://iegy.net)** — info@iegy.net
