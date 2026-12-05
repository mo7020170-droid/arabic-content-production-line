# card.json — ملف بيانات الكارت (للفحص قبل الرندر)

يتكتب جنب كل PNG من نفس السكريبت اللي بيرسم. `text_check.py --card card.json --expect expect.json` بيفحصه.

| الحقل | النوع | بيتفحص إزاي |
|---|---|---|
| `title`, `line2`, `kind`, `name`, `badge`, `hook`, `brand`, `cta` | نص بيترسم | بودي: أي رقم/نسبة/عملة/رابط/@/محرف مخفي = رفض |
| `time_chip` | حقل معلن | لازم يساوي `expected.time_chip` من السكريبت بالحرف، وإلا declared_mismatch |
| `episode` | حقل معلن | زيه، مع `expected.episode` |
| `schema`, `hash`, `text_sha256`, `size`, `file` | وصفي | مسموح |
| أي حقل تاني | | `unknown_field` = رفض |

القيم المعلنة اللي اتحقق منها بتتسمح كحرفيات جوه نص البودي («ح٩» أو «الساعة ٣:١٠ ص»). السكريبت يقدر يزوّد حرفيات بـ`expected.allow`.

## تطابق الأسماء مع cardgen (للتنسيق مع لينا)
لينا هتكتب: `title, line2, kind, time_chip, cta`. cardgen بياخد `--name --badge --hook --brand` والـCTA من البيئة.
المقترح للتطابق: `title`→name، `line2`→hook، `cta`→CTA_TEXT. **تعارضين محتاجين ردها:**
١) `kind`: لو هو نوع الكارت (cover/quote...) فده وصفي مش نص مرسوم. لو هو نص بيترسم (زي التصنيف badge) يتفحص كبودي. أي واحد؟ حاليًا الكود بيعامله كبودي (أشد).
٢) رقم الحلقة (ح٩): مفيش له حقل في قايمتها. يا حقل `episode`، يا يفضل جوه `title` ويتعلن في `expected.allow`.
