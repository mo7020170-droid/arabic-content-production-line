# سجل الأخطاء (errors.py)

مكان واحد لكل خطأ: نصه **بالحرف** ومحاولاته وسببه لما يتثبت. الملف `errors.jsonl` append-only، مفيش تعديل ولا حذف.

```bash
python3 errors.py log --where "youtube-upload" --error-file err.txt --file out/v.mp4 --session lease-1 --by رانيا   # -> E-0001
python3 errors.py retry E-0001 --result fail --error-file err2.txt --session lease-2
python3 errors.py retry E-0001 --result ok --session lease-3
python3 errors.py resolve E-0001 --cause "سبب مثبت" --by رانيا
python3 errors.py list --open
python3 errors.py show E-0001
```
- نص الخطأ بيتقرا من ملف، مش من سطر الأوامر. نص فاضي مرفوض.
- `retry` بنتيجة fail لازم نص خطأ. `resolve` لازم سبب واسم اللي قرّر. السبب هنا بيتكتب لما يبقى مثبت، مش «مرجّح».
- الحالات: open ← recovered (محاولة نجحت) ← resolved (سبب مكتوب).
- مش بيعيد المحاولة ولا بيشغّل حاجة، ومش موصول بـ`ledger.py` ولا بـ`upload_log.py` تلقائيًا (ده بند الربط لاحقًا). `upload_log.py` ليه لوج محاولات خاص بيه للرفع.
- هاش الملف بيتسجل بنوعه `sha256:`.
- مجرَّب: ٦ اختبارات في `tests/test_errors.py`، والمجموع ٨٣ ناجح.
