# اختبار R05 على Windows 10 أو 11 بنظام x64

يشغّل هذا الاختبار نسختي Portable والمثبّت من الحزمة التي اختُبرت على Windows Server. يقيس قبول واجهة R05 على الجهاز الذي شُغّل عليه. قياسات الأداء المرجعية في WINDOWS-QUALITY.md لها اختبار مستقل.

## تجهيز الجهاز

- استخدم جلسة محلية مفتوحة على Windows 10 أو 11 بمعالج Intel أو AMD x64. خصّص حساب اختبار لا توجد به نسخة MoDocs R05 مثبتة. المثبّت التجريبي غير موقّع، والاختبار يثبّته للحساب ثم يزيله. احفظ عملك قبل تبديل سطح المكتب.
- افتح PowerShell 7 x64 بصلاحيات المسؤول لتطبيق قواعد حظر الاتصال الصادر أثناء الاختبار. يلزم وجود 7-Zip وأمر `7z` في PATH ومترجم ‎.NET Framework‎ المرفق مع Windows. اترك مساحة للحزمة المضغوطة والنسختين المستخرجتين.
- نزّل [أرشيف المصدر الخاص بنسخة الاختبار](https://github.com/iegy/modocs/archive/d707456d417f505c5a233f8264f676acb34ad8e4.zip) وفك ضغطه، أو استخدم نسخة الفرع المحلية المطابقة. افتح الطرفية في **جذر المستودع المستخرج** حيث يوجد مجلدا `src` و`tests`.
- نزّل [حزمة الاختبار MoDocs-R05-x64](https://github.com/iegy/modocs/actions/runs/47062942677/artifacts/15698321223) إلى Downloads. قد يتطلب تنزيلها تسجيل الدخول إلى GitHub. سجّل GitHub انتهاء صلاحيتها في 10 ديسمبر 2026. يحتوي الأرشيف الخارجي على المثبّت وPortable وملف SHA256SUMS. [سجل إنتاج الحزمتين](https://github.com/iegy/modocs/actions/runs/47062942677/job/144102736440)

## التشغيل

نفّذ الأوامر من جذر المستودع في نافذة PowerShell نفسها. عدّل مسار التنزيل إذا تغيّر اسم الأرشيف أو مكانه. يتحقق أول أمر فحص من بصمة الأرشيف الخارجي التي نشرها GitHub.

```powershell
$ErrorActionPreference = 'Stop'
$archive = Join-Path $HOME 'Downloads\MoDocs-R05-x64.zip'
$expected = 'a631da4f5a03127540e79bd58ca5045c269ec761062a7b015d8c49b72f2c4600'
if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $expected) {
    throw 'Unexpected artifact SHA-256'
}
$work = Join-Path $env:TEMP ('MoDocs-R05-' + [guid]::NewGuid())
Expand-Archive -LiteralPath $archive -DestinationPath "$work\packages"
& .\src\windows\shell\test\client.ps1 -Work $work
```

سيتبدّل سطح المكتب مؤقتًا. اترك الجلسة مفتوحة من دون استخدام الفأرة أو لوحة المفاتيح حتى يعود سطح المكتب السابق. يشغّل الاختبار Portable مع مستند تجريبي، ثم يفحص النسخة المثبّتة مع قواعد الحظر، وتبديل التبويبات، والكتابة بالعربية والإنجليزية، والحفظ إلى نسخة وإعادة فتحها، وحماية الأصل والتصدير والإلغاء. يحوي مجلد `gui` المخرجات الفعلية.

## إرجاع النتيجة

بعد عودة سطح المكتب، نفّذ الآتي في النافذة نفسها، حتى إذا أعطى الاختبار خطأ بعد إنشاء مجلد الأدلة.

```powershell
if (Test-Path "$work\gui") {
    Compress-Archive -LiteralPath "$work\gui" -DestinationPath "$work\R05-evidence.zip"
    Write-Output "$work\R05-evidence.zip"
}
```

شارك ملف الأدلة هنا، أو رسالة الخطأ إن لم يُنشأ. يتضمن الأرشيف سجلات وصورة لسطح الاختبار وقد تتضمن السجلات مسارات محلية. يسجّل `host.txt` نوع Windows ورقم بنائه. يتطلب القبول نجاح الاختبار وعودة سطح المكتب ووجود النسخة المحفوظة والدليل على محتواها. تُراجع النتائج على إصدار Windows المسجّل، وتظل تغطية الإصدارات الأخرى مفتوحة.
