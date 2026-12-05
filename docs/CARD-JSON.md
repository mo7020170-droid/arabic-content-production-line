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
