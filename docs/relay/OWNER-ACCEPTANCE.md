# Owner workstation acceptance · اختبار القبول على جهاز المالك

Use a fresh copy of the synthetic fixtures on Windows 10 i3-4130/4 GB and separately on native Windows 11 x64. Record RC version, architecture, package SHA-256, OS build, DPI, available RAM and printer model. أجرِ الاختبار على نسخة من الملفات التجريبية، وسجّل الإصدار والبصمة ومواصفات الجهاز والطابعة. [Fixtures](../../tests/fixtures/windows-engine/) · [Development package and hashes](HANDOFF.md#verified-development-packages-for-owner-review)

For every case record Pass / Fail / N/A with reason, actual result, notes, evidence path and issue ID for each OS and distribution. لكل حالة سجّل ناجح أو فاشل أو لا ينطبق مع السبب والنتيجة الفعلية والملاحظات ومسار الدليل ورقم المشكلة. All owner results below are pending. Use the [fillable result sheet](owner-kit/results.csv) for each workstation and distribution. طابق [بصمات الملفات التجريبية](owner-kit/fixture-SHA256SUMS) قبل البدء وبعد اختبار الحفظ.

| ID | Steps / خطوات الاختبار | Expected / النتيجة المتوقعة | Actual, notes, evidence, issue |
| --- | --- | --- | --- |
| UI-01 | Launch offline. Toggle Arabic/English, each of four palettes and Light/Dark/Automatic. Open Settings/About by keyboard. افتح البرنامج دون إنترنت وبدّل اللغة والسمات الأربع والأوضاع الثلاثة ثم افتح الإعدادات وحول بلوحة المفاتيح. | RTL/LTR and visible focus follow the selection. The correct publisher link is reachable. اتجاه صحيح وتركيز ظاهر ورابط الناشر قابل للوصول. | Pending / قيد الانتظار |
| TAB-01 | Open writer.docx, calc.xlsx and impress.pptx. Pin Slides, drag the other two in horizontal and vertical layouts, enable session restore and restart. افتح الملفات الثلاثة وثبّت العرض وغيّر ترتيب الملفين في الوضعين ثم أعد التشغيل بعد تفعيل استعادة الجلسة. | Pinned tab stays first and the correct document remains editable. يبقى التبويب المثبت أولاً ويظل المستند الصحيح قابلاً للتحرير. | Pending / قيد الانتظار |
| SAVE-01 | Edit the Writer fixture in Arabic and English, cancel close, save a new copy, reopen it and compare the original SHA-256. عدّل المستند بالعربية والإنجليزية وألغِ الإغلاق ثم احفظ نسخة جديدة وافتحها وقارن بصمة الأصل. | Copy retains edits, source hash unchanged. تحتفظ النسخة بالتعديلات وتبقى بصمة الأصل مطابقة. | Pending / قيد الانتظار |
| PRINT-01 | Preview two Writer pages, move forward/back, print them and a Calc sheet to a physical printer. اعرض صفحتين وتنقّل بينهما ثم اطبعهما وورقة حساب على طابعة فعلية. | Page order, Arabic text, numbers, margins and selected range match preview. يطابق ترتيب الصفحات والنص والأرقام والهوامش والنطاق المعاينة. | Pending / قيد الانتظار |
| SHEET-01 | Open [budget.xltx](../../tests/fixtures/windows-sheets/budget.xltx). Confirm B4 equals 13. Change B2 to 10, save as a fresh XLSX and reopen it. افتح القالب وتحقق من أن B4 تساوي 13، ثم غيّر B2 إلى 10 واحفظ نسخة XLSX جديدة وأعد فتحها. | B4 is 16 and retains its SUM formula and two-decimal number format. The template remains unchanged. تصبح النتيجة 16 وتبقى صيغة الجمع والتنسيق بمنزلتين عشريتين وبصمة القالب كما هي. | Pending / قيد الانتظار |
| SHEET-02 | Open the budget template. Enable Wrap cell text on A1. Select B2, choose Freeze rows and columns, save a fresh XLSX and reopen it. Scroll down and across. افتح قالب الميزانية وفعّل التفاف النص في A1، وحدد B2 واختر تجميد الصفوف والأعمدة، ثم احفظ نسخة XLSX جديدة وأعد فتحها ومرّر لأسفل وإلى الجانب. | A1 retains wrapping. Row 1 and column A stay visible while scrolling. The original hash matches. يبقى التفاف النص في A1 ويظل الصف الأول والعمود A ظاهرين أثناء التمرير وتطابق بصمة الأصل قيمتها السابقة. | Pending / قيد الانتظار |

## Deferred verification ledger

| Owner | Work remaining | Evidence and completion gate |
| --- | --- | --- |
| R07.3 / R23 | Native visuals, DPI, keyboard, High Contrast, upstream localization, physical print, owner Windows 10 and separate Windows 11 x64 testing | Use the cases above on each RC. Review the exact development images alongside final results. |
| R17 / R23 | Cold Writer exceeds target at 5.924 s and 408.2 MiB on constrained Server. The [R09 bb86ced measurement](evidence/r09/performance-bb86ced/) was 4.248 s and 408.8 MiB. Measure native reference performance, large documents, soak, startup and memory. | [Raw samples](evidence/r07.3/performance-e8a771c/) · [Quality budgets](WINDOWS-QUALITY.md) |
| R09–R16 / R22 | Extend the kit with each implemented format and operation across seven editors, all ten signature features, Mo Arabic, Archive, Automation and Batch, Mo Drop — Powered by Jisr, offline safety, originals, recovery and encryption. | [Format matrix](FORMAT-MATRIX.md) · [Integrated scenarios](WINDOWS-QUALITY.md) |
| R18 / R19 | Verify RC install, update, uninstall, Portable, help, bilingual searchable manual and website links. Collect owner findings, fix and retest, then obtain explicit production approval. | [Acceptance gates](ACCEPTANCE.md) |
| Deferred | Preserve Android and Store scope and safe artifact housekeeping under existing retention rules. | [Master plan](MASTER-PLAN.md) · [Housekeeping](https://github.com/iegy/modocs/pull/18#issuecomment-7411926949) |

[Mohammed Hussein | iegy.net](https://iegy.net)
