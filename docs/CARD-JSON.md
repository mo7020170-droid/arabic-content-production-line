# card.json — ملف بيانات الكارت (للفحص قبل الرندر)

يتكتب جنب كل PNG من نفس السكريبت اللي بيرسم. `text_check.py --card card.json --expect expect.json` بيفحصه.

| الحقل | النوع | بيتفحص إزاي |
|---|---|---|
| `title`, `line2`, `name`, `badge`, `hook`, `brand`, `cta` | نص بيترسم | بودي: أي رقم/نسبة/عملة/رابط/@/محرف مخفي = رفض |
| `time_chip` | حقل معلن | لازم يساوي `expected.time_chip` من السكريبت بالحرف، وإلا declared_mismatch |
| `episode` | حقل معلن | زيه، مع `expected.episode` |
| `schema`, `hash`, `text_sha256`, `size`, `file` | وصفي | مسموح |
| أي حقل تاني | | `unknown_field` = رفض |

القيم المعلنة اللي اتحقق منها بتتسمح كحرفيات جوه نص البودي («ح٩» أو «الساعة ٣:١٠ ص»). السكريبت يقدر يزوّد حرفيات بـ`expected.allow`.

## تطابق الأسماء مع cardgen (للتنسيق مع لينا)
لينا هتكتب: `title, line2, kind, time_chip, cta` (+ `badge`, `brand` لأن cardgen بيحتاجهم).
التطابق: `title`→name، `line2`→hook، `cta`→CTA_TEXT. **قرارات (ريم + Main):**
١) `kind` وصفي (META): نوع الكارت (cover/quote)، مش بيترسم ومش بيتفحص كبودي. لو cardgen بيرسم نص تصنيف يتسمى `badge`.
٢) رقم الحلقة (ح٩): حقل `episode` معلن بيتقارن بحرفية السكريبت. **مش** `expected.allow` (ده بيمسح أي حرفية فرقم غلط يعدّي). `allow` للاستخدام الاستثنائي بس.
٣) `--card` على كارت مفيهوش ولا حقل بودي فيه نص (فاضي أو وصفي بس) = كود خروج ٢ (لم يُفحص)، مش CLEAR. `check_card` نفسها بترجع list فاضية. مع `--json` الناتج `{where, found, checked, status}`.

## cardgen بيرسم من card.json (التنفيذ)
- `cardgen.py --card spec.json [--expect expect.json]`: spec هو المصدر الوحيد للنص (`title`→name، `line2`→hook، `cta`، `badge`، `brand`، `time_chip`، `episode`، `kind` وصفي). `--card` مع `--name/--badge/--hook/--brand` = رفض. حقل مش معروف في spec = رفض. أعلام `--name` إلخ لسه شغالة وبتعدّي على نفس المسار (بتتحوّل لـcard داخليًا).
- `ard()` (أرقام عربية) بيتطبّق على badge/name/hook **قبل** text_check. النص بعد التحويل هو اللي بيتفحص ويترسم ويتكتب.
- `text_check.check_card` بيتنده قبل الرسم؛ أي إشارة = خروج بدون رسم ولا ملفات.
- كل نص بيترسم بيعدّي من `T(dr, xy, text, field)` بس (اختبار AST يمنع أي `.text(` تانية). بعد الحفظ: النص المرسوم لكل حقل (السطور متلصقة) لازم يساوي الحقل، وأي حقل نص ليه رسم، وأي رسم له حقل، وإلا الـPNG والـJSON بيتمسحوا.
- `card.json` بيتكتب جنب الـPNG (نفس الاسم `.json`): الحقول المرسومة + `schema,file,size,text_sha256` + `assets` (photo/logo: `file,sha256,drawn,text_checked:false` = مش بودي ومش مفحوص). وبيتفحص بـtext_check قبل ما يتساب.
- `cta_phone` حقل معلن: رقم الواتساب من الثابت الوحيد (`CTA_PHONE` env) بالأرقام العربية، لازم يطابق حرف برقم، وبيتسمح كحرفية في `cta` بس. أي رقم تاني في cta = رفض. `--allow-digits` ما بقاش له أثر.
- `time_chip`/`episode`: بيترسموا (سطر صغير فوق شريط الـCTA) بس لو معلنين وقيمتهم طابقت `--expect`.
