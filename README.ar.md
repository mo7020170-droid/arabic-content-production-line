# خط إنتاج المحتوى العربي

خط إنتاج مفتوح المصدر بيحول كتالوج المنتجات لمحتوى سوشيال جاهز للمراجعة:
**ملف الكتالوج ← كابشنز عربية ← كروت براند ← ريل رأسي.**

مبني للمحتوى العربي (من اليمين للشمال) بأدوات مجانية بس: Python + Pillow + ffmpeg.

## بيعمل إيه

1. `cardgen.py` — بيرسم كارت 1080x1350 لأي منتج (نص عربي بـPillow مع libraqm، شارة نوع المنتج، تدرج لوني، شريط CTA). محتاج خطوط Noto Sans Arabic (مثال: /usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf).
2. `build_catalog_pack.py` — وضع الدفعة: بيقرا ملف الكتالوج وبيطلع كارت وكابشن مسودة لكل منتج.
3. `build_reel.py` — بيحول الكروت لريل 1080x1920 بحركة Ken Burns ونغمات متولدة محليًا (من غير أي عينات خارجية).

## التشغيل

```bash
pip install -r requirements.txt
export CTA_PHONE=01XXXXXXXXX
python3 build_catalog_pack.py sample_catalog.csv output/
python3 build_reel.py output/reel.mp4 output/card-01-prompts.png output/card-02-coloring.png
```

## قواعد المحتوى

السكريبتات بتوحد الأرقام العربية وبتشيل الحروف اللاتينية وعلامة «|» من العناوين، وبتظبط مستوى الصوت في الريل. الباقي قواعد مراجعة يدوية مش مدمجة في الكود: مفيش أسعار في الكابشنز، مفيش وعود بنتائج، أي ادعاء يتحقق من ملف المنتج المباع، مكان الـCTA، واعتماد المراجعة البشرية قبل أي نشر. شوف docs/QA-CHECKLIST.md.
