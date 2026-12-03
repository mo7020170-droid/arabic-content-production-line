#!/usr/bin/env python3
"""check_cards.py — فحص آلي للكروت بعد التوليد، قبل ما أي حد يشوفها.

الفحص بيغطي الأخطاء اللي بتعدي من غير ما حد ياخد باله: كارت فاضي، مقاس غلط،
شريط الزرار مش مرسوم، شريط الزرار لازق في الحافة (شريط الرد في الستوري بيغطيه)،
نص لازق في حدود الكارت (بيتقص)، وكابشن فيه سعر أو رقم أو وعد.

الاستخدام:
  python3 check_cards.py <dir> [--size 1080x1350] [--min-cta-bottom 40]
  python3 check_cards.py /downloads/tpack-story --size 1080x1920 --min-cta-bottom 200

يرجع 1 لو أي كارت فيه مشكلة. الفحص ده مش بديل عن المراجعة بالعين.
"""
import argparse
import json
import os
import sys

from PIL import Image, ImageStat

import caption_lint

NEAR_WHITE = 250  # أبيض نقي: خلفيات القوالب الفاتحة بتوصل ٢٤٣ ومش بنديها أبيض


def _white_ratio(img, box):
    crop = img.crop(box).convert('L')
    hist = crop.histogram()
    total = crop.size[0] * crop.size[1]
    return (sum(hist[NEAR_WHITE:]) / total) if total else 0.0


def _band_stddev(img, box):
    return ImageStat.Stat(img.crop(box).convert('L')).stddev[0]


def _row_mode_fraction(px, y, W, step=4):
    """نسبة أشهر لون في الصف: شريط الزرار لون واحد صريح، والخلفية تدرج فمفيش لون غالب."""
    counts = {}
    for x in range(0, W, step):
        c = px[x, y]
        counts[c] = counts.get(c, 0) + 1
    return max(counts.values()) / (W / step)


def find_cta_strip(img):
    """أطول شريط بلون واحد في آخر ٤٥٪ من الكارت (شريط الزرار): (أول صف، آخر صف)."""
    rgb = img.convert('RGB')
    W, H = rgb.size
    hist_rows = []
    px = rgb.load()
    for y in range(int(H * 0.55), H):
        hist_rows.append((y, _row_mode_fraction(px, y, W)))
    runs, start = [], None
    for y, ratio in hist_rows:
        if ratio > 0.55:
            if start is None:
                start = y
            end = y
        elif start is not None:
            runs.append((start, end))
            start = None
    if start is not None:
        runs.append((start, end))
    return max(runs, key=lambda r: r[1] - r[0]) if runs else None


def check_card(path, expected=None, min_bytes=15000, min_cta_bottom=40):
    """قايمة مشاكل بالعربي. قايمة فاضية = الكارت عدى."""
    if not os.path.isfile(path):
        return ['card.png مش موجود']
    size_bytes = os.path.getsize(path)
    if size_bytes < min_bytes:
        return [f'الملف صغير ({size_bytes} بايت) — يمكن الكارت طالع فاضي']
    try:
        img = Image.open(path)
        img.load()
    except Exception as exc:  # صورة تالفة
        return [f'مش صورة صالحة: {exc}']

    problems = []
    W, H = img.size
    if expected and (W, H) != expected:
        problems.append(f'المقاس {W}×{H} مش {expected[0]}×{expected[1]}')
    if ImageStat.Stat(img.convert('L')).stddev[0] < 6:
        problems.append('الكارت شبه فاضي (مفيش تدرج ولا نص)')

    SC = min(W / 1080.0, H / 1350.0)
    strip = find_cta_strip(img)
    if not strip:
        problems.append('شريط الزرار مش موجود')
    else:
        top, bottom = strip
        if bottom - top < int(60 * SC):
            problems.append(f'شريط الزرار قصير ({bottom - top}px)')
        margin = H - bottom
        if margin < min_cta_bottom:
            problems.append(f'شريط الزرار لازق في الحافة (هامش {margin}px < {min_cta_bottom}px) — شريط الرد بيغطيه')
        text_zone = (0, int(300 * SC), W, top - int(20 * SC))
        if text_zone[3] > text_zone[1] and _band_stddev(img, text_zone) < 6:
            problems.append('مفيش نص ظاهر فوق شريط الزرار')

    # نص متقص: التدرج وحده ناعم (انحراف معياري شبه صفر)، فأي تفاصيل في أول/آخر ٨ بكسل = نص لازق في الحد
    frame = 8
    if max(_band_stddev(img, (0, 0, W, frame)), _band_stddev(img, (0, H - frame, W, H))) > 10:
        problems.append('نص لازق في حدود الكارت (ممكن يكون متقص)')

    caption = os.path.join(os.path.dirname(path), 'caption.txt')
    if not os.path.isfile(caption):
        problems.append('caption.txt مش موجود')
    else:
        lines = [l.strip() for l in open(caption, encoding='utf-8') if l.strip()]
        if not lines:
            problems.append('caption.txt فاضي')
        for line in lines:
            bad = caption_lint.lint(line)
            if bad:
                problems.append(f'كابشن فيه مشكلة ({", ".join(bad)}): {line[:40]}…')

    if not os.path.isfile(os.path.join(os.path.dirname(path), 'pack.md')):
        problems.append('pack.md مش موجود')
    return problems


def cards_in(root):
    if os.path.isfile(os.path.join(root, 'card.png')):
        return [root]
    return sorted(os.path.join(root, d) for d in os.listdir(root)
                  if os.path.isfile(os.path.join(root, d, 'card.png')))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root', help='مجلد فيه card.png أو مجلد جواه مجلدات كل واحد فيه card.png')
    ap.add_argument('--size', default=None, help='المقاس المتوقع WxH (مثال 1080x1350)')
    ap.add_argument('--min-cta-bottom', type=int, default=40, help='أقل هامش تحت شريط الزرار (الستوري ٢٠٠)')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    expected = tuple(int(x) for x in a.size.split('x')) if a.size else None

    report, failed = [], 0
    for folder in cards_in(a.root):
        path = os.path.join(folder, 'card.png')
        problems = check_card(path, expected, min_cta_bottom=a.min_cta_bottom)
        name = os.path.basename(os.path.normpath(folder))
        report.append({'card': name, 'path': path, 'problems': problems})
        if problems:
            failed += 1
            if not a.json:
                print(f'FAIL {name}')
                for p in problems:
                    print(f'     - {p}')
        elif not a.json:
            print(f'OK   {name}')

    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    else:
        print(f'النتيجة: {len(report) - failed}/{len(report)} كارت عدى')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
