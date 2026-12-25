# طريقة رفع MoDocs على متجر مايكروسوفت

الرفع والموافقة على الشروط يتمان من حسابك أنت. لا يوجد في هذا المجلد أي كلمة سر أو مفتاح.

1. افتح [Partner Center](https://partner.microsoft.com/dashboard/apps-and-games/overview) وادخل على **MoDocs** (رقم المنتج `9PC64DN2B706`)، ثم **Start submission**.
2. **Pricing and availability:** السعر Free، واختر الدول.
3. **Properties:** الفئة **Productivity**. الموقع `https://iegy.net/modocs/`، والدعم `info@iegy.net`، وسياسة الخصوصية من `questionnaires.md`.
4. **Age ratings:** أجب من الحقائق في `questionnaires.md`.
5. **Packages:** ارفع `MoDocs-Windows.msixupload`. ليس موقّعًا لأن مايكروسوفت هي التي توقّعه بعد المراجعة. لا تعطه لأحد كملف تثبيت.
6. **Store listings:** أضف العربية والإنجليزية وانسخ النص من `listing-ar.md` و`listing-en.md`. الصور في `screenshots`: التي تبدأ بـ `store-ar` للعربية و`store-en` للإنجليزية. الشعارات في `logos`.
7. **Submission options:** انسخ من `certification-notes.md` الملاحظات وسبب الصلاحية `runFullTrust`.
8. راجع كل صفحة ثم اضغط **Submit for certification**.

## لو ظهر رفض
- **الهوية غير مطابقة:** تأكد أنك داخل منتج MoDocs نفسه.
- **الإصدار أقدم:** كل رفع جديد يحتاج رقمًا أعلى ينتهي بصفر، مثل `0.8.2.0`.
- أي سبب آخر: أرسل نص الرسالة كما هو.

## التحديث لاحقًا
ابنِ حزمة برقم أعلى من تشغيل **Store package** على GitHub، ثم **Update** في نفس المنتج.

## Notes in English
Identity, publisher and product ID come from `packaging/store-identity.json` and are checked in the final package. `reports/` holds the packaged feature log, the upgrade and uninstall result and the Windows App Certification Kit output, including anything that did not pass. Certification and publication are Microsoft's decision and have not happened yet.
