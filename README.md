# Arabic Content Production Line

Open-source pipeline that turns a product catalog into ready-to-review social content:
**catalog CSV → Arabic captions → branded cards → vertical reel.**

Built for right-to-left Arabic content with free tools only (Python + Pillow + ffmpeg).

## What it does

1. `cardgen.py` — renders a branded 1080x1350 card for any product (Arabic RTL text via Pillow with libraqm, category badge, gradient, CTA strip). Requires the Noto Sans Arabic fonts (e.g. /usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf).
2. `build_catalog_pack.py` — batch mode: reads a catalog CSV and generates a card plus a draft caption for every product.
3. `build_reel.py` — turns the cards into a 1080x1920 (9:16) reel with a Ken Burns zoom and locally generated tones (no external audio).

## Quick start

```bash
pip install -r requirements.txt    # Pillow
# ffmpeg must be installed
export CTA_PHONE=01XXXXXXXXX       # your WhatsApp order number
python3 build_catalog_pack.py sample_catalog.csv output/
python3 build_reel.py output/reel.mp4 output/card-01-prompts.png output/card-02-coloring.png
```

## Content rules

The scripts unify Arabic digits (٠١٢٣) and strip Latin glyphs and `|` from card titles, and the reel audio is normalized (loudnorm I=-16 TP=-3, alimiter 0.7079). The rest are manual review rules, not enforced in code: no prices in captions, no result promises, every claim verified against the sold product file, CTA placement above y=1550, and human QA approval before anything ships. See docs/QA-CHECKLIST.md.

## Docs

- docs/VISUAL-IDENTITY.md — sizes, fonts, colors, audio spec.
- docs/QA-CHECKLIST.md — the review checklist applied before anything ships.
- docs/ADD-A-TEMPLATE.md — add a new product type in 5 steps.
- docs/APPROVALS.md — how a file gets fingerprinted and signed off by a named person.
- docs/LEDGER.md — the one task ledger, its states, and what it does and does not record.
- docs/NOT-BUILDING.md — what we deliberately do not build, with the reason and the condition that would reopen each item.
- docs/KDP-AI-DISCLOSURE.md — the AI disclosure rule: the copyright page inside the book must say the same thing we declare to Amazon on text, images and translation.
- docs/KDP-PUBLICATIONS.md — every KDP book uploaded, with the declaration that went with it.

## Checks

`python contrast_check.py` checks the card palettes for readable contrast (WCAG ratio 4.5 or more). `python caption_lint.py captions.txt` flags prices, Latin digits, result promises and more than five hashtags, and names the flagged line. Run it with `--write-baseline b.json` to record today's numbers, then with `--baseline b.json` on the next batch: it prints `regressions:` and lists any rule that got worse or any drop in clean captions. The exit code is 1 when any caption is flagged or a regression is found, and 0 only when every caption is clean. Plain percentages are not flagged (educational captions use them); discounts are caught through the word «خصم». `python -m pytest -q` runs the tests (needs `pip install -r requirements-dev.txt`). `./check.sh` runs all of them in one go and exits non-zero if anything fails. `python font_coverage.py "نص"` lists characters the card font cannot draw (they would show as boxes). `cardgen.py` now measures the name and hook with `fit_text.py` and shrinks them to fit above the CTA strip. None of them replaces the manual review above.

### ملاحظة المراجعة
- `--size WxH`: المقاس بيتحسب من العرض والطول معًا عشان النص ميخرجش بره في أي مقاس.
- `--photo`: الصورة بتتصغر تلقائيًا وتتخطى لو مفيش مساحة كافية فوق شريط الـCTA.
- خانة `claims` في الكتالوج: مراجعة يدوية قبل الاعتماد (مصدر مؤكد، بلا وعود نتائج، أرقام عربية).

### التبعيات الخارجية
- Pillow (مطلوب)، pytest وfonttools للاختبارات (`requirements-dev.txt`)، rembg اختياري لـ `remove_bg.py` (رخصة MIT).

`python remove_bg.py in.jpg out.png` removes a photo background and saves a transparent PNG. It needs `pip install rembg` (MIT, optional, not in requirements.txt). Check the edges by eye on every real product photo before using it.
