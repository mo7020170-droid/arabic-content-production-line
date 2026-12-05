# فحص النص المصدر (text_check.py) — الفحص الأساسي

بيفحص **النص اللي بيتحط في الكارت قبل الرندر**. حتمي: مفيش OCR ولا ثقة ولا هلوسة.

## النطاق
- **نصوص البودي** (`title, line2, name, badge, hook, brand, cta`): أي حرف رقم Unicode (٠-٩ و۰-۹ وعرض كامل ولاتيني)، نسبة (% ٪)، علامة أو كلمة عملة (جنيه، ج.م، دولار، ريال، درهم، EGP، USD، LE)، رابط، `@اسم`، ومحارف مخفية = رفض.
- **الحقول المعلنة** `time_chip` و`episode`: **مش بتتمنع، بتتقارن بالحرف** بقيمة السكريبت (`expected`). اختلاف = `declared_mismatch`، حقل معلن من غير قيمة متوقعة = `declared_unverified`. القيمة اللي اتحقق منها بتتسمح كحرفية جوه نص البودي («ح٩»، «الساعة ٣:١٠ ص»). السكريبت يزوّد حرفيات بـ`expected.allow`. أي رقم بره الحرفيات دي بيتمنع.
- حقل مش معروف في card.json = `unknown_field` (رفض). الوصفي (`schema, hash, text_sha256, size, file`) مسموح. شكل الملف في `docs/CARD-JSON.md`.

```bash
python3 text_check.py texts.txt [--allow "٣:١٠"]       # سطر = نص (أو - من stdin)
python3 text_check.py --csv cards.csv --col title --col line2
python3 text_check.py --card card.json --expect expect.json
```
```python
text_check.check_text("الساعة ٣:١٠ ص", allow=["٣:١٠ ص"])   # [] 
text_check.check_card(card_dict, {"time_chip": "٣:١٠ ص", "episode": "ح٩"})   # list
```
الدوال بترجع **list** من `(kind, matched)`. **كود الخروج للـCLI بس:** 0 كل النصوص اتفحصت وما فيهاش إشارة، 1 لقى إشارة، 2 مفيش نص اتفحص (وفي `--card`: مفيش ولا حقل بودي فيه نص) أو الملف مش UTF-8 أو مش موجود.

## حدود
- الأرقام المكتوبة حروف («الساعة تلاتة»، «خمسين جنيه») مش بتتمسك (غير كلمة العملة). اختبار بيوثّق ده. مفيش فئة «time» في الكود: الوقت بأرقام بيتمسك كـdigit، والمعلن بيتقارن.
- «لقيت إشارة» مش «النص سليم».
- **مش موصول** بـcardgen لسه (بعد اعتماد ريم).
- **اتجرّب:** عدد الاختبارات: انظر pytest في `tests/test_text_check.py`.
