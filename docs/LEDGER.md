# سجل المهام (ledger.py)

## بيعمل إيه
مكان واحد تقرا منه حالة الشغل في خط الإنتاج: إيه اللي شغال، مين مسؤوله، وصل لفين، ومين اعتمده.

```bash
python3 ledger.py add --title "حزمة قالب الأسبوع ١" --owner "رانيا" --role "تقني" --due 2026-12-04T11:00
python3 ledger.py move T-0001 --to "In Progress" --by "رانيا" --role "تقني"
python3 ledger.py attach T-0001 --file out/post/card.png     # بيسجل البصمة
python3 ledger.py move T-0001 --to "Under Review" --by "رانيا"
python3 ledger.py approve T-0001 --by "ريم" --role "مراجعة المحتوى"
python3 ledger.py move T-0001 --to "Completed" --by "رانيا"
python3 ledger.py list --open
python3 ledger.py show T-0001
python3 ledger.py summary        # ملخص يغذي تقرير الليل
```

## الحالات والانتقالات
`Pending → Assigned → In Progress → Under Review → Approved → Completed`
ومن أي حالة تقدر تروح لـ `Failed`. و`Under Review` ممكن ترجع لـ `In Progress` (رفض وتصحيح).
أي انتقال مش في الخريطة بيترفض برسالة. الاعتماد بيحصل من `Under Review` بس.

## السجل append-only
ملف `ledger.jsonl`، سطر JSON لكل حدث. مفيش تعديل ولا حذف — التصحيح حدث جديد، والتاريخ بيفضل كامل.

## حدود الحقيقة (مهم)
- السجل ده حقيقة **خط الإنتاج** بس: إيه اللي اتعمل، بإيه، ومين اعتمده.
- **موافقات حميدو وقراراته** مرجعها مكان تاني — السجل بيسجل الاعتماد اللي حصل، مش بيدّي موافقة.
- أي شغل **بره خط الإنتاج** مش مسؤولية السجل.
- **تقرير الليل مش بيتكتب من هنا.** السجل بيدي `summary`، وصاحب التقرير هو اللي بيكتبه.

## مش من شغله
مش بيوافق، مش بيوزّع شغل، مش بينشر، مش بيبعت، مش بيقيّم حد، ومش بيمنع حد من الشغل.
