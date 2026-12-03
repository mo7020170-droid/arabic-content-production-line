#!/usr/bin/env python3
# build_catalog_pack.py — من كتالوج المتجر لحزمة مسودات كاملة: كارت + كابشن لكل منتج
# Usage: python3 build_catalog_pack.py CATALOG_CSV OUTDIR
import csv, os, re, subprocess, sys

PALETTES = {
    'coloring': ('#4a2c6d', '#8e5ea8'),   # كتب تلوين: بنفسجي
    'prompts':  ('#0a3d2e', '#1d7a5f'),   # بنوك برومبتات: أخضر
    'course':   ('#1b2a4a', '#b0621f'),   # كورسات: كحلي/برتقالي
}
BADGES = {'coloring': 'كتاب تلوين للأطفال', 'prompts': 'بنك برومبتات', 'course': 'كورس عربي'}
HOOKS = {
    'coloring': 'صفحات تلوين جاهزة للطباعة في البيت',
    'prompts': 'برومبتات جاهزة للنسخ واللصق بالعربي',
    'course': 'يتعلم خطوة بخطوة من الصفر',
}
import os
CTA_RAW = os.environ.get('CTA_PHONE')
if not CTA_RAW:
    raise SystemExit('CTA_PHONE environment variable is required (your WhatsApp order number, e.g. 01XXXXXXXXX)')
CTA = 'اطلبه واتساب ' + CTA_RAW.translate(str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩'))
AR_DIGITS = str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩')

def classify(name):
    if 'تلوين' in name: return 'coloring'
    if 'برومبتات' in name or 'برومبت' in name: return 'prompts'
    return 'course'

def clean_title(name):
    # خد الجزء اللي فيه أكتر حروف عربية (قبل أو بعد |)، وشيل أي حاجة مش عربي/رقم/مسافة
    parts = name.split('|')
    def arabic_count(s): return len(re.findall(r'[\u0600-\u06FF]', s))
    t = max(parts, key=arabic_count)
    t = re.sub(r'[^\u0600-\u06FF0-9 ]', ' ', t)
    t = re.sub(r'\s{2,}', ' ', t).strip()
    return t.translate(AR_DIGITS)

def caption_for(name, kind):
    t = clean_title(name)
    if kind == 'coloring':
        hook = 'طفلك هيحب يلونها 🎨'
        body = f'{t}: صفحات تلوين للأطفال جاهزة للطباعة في البيت. {CTA}'
    elif kind == 'prompts':
        hook = 'بتقف قدام البوست فاضي؟'
        body = f'{t}: برومبتات جاهزة بالعربي تكتب بيها شغلك بسرعة. {CTA}'
    else:
        hook = 'عايز تتعلم من الصفر؟'
        body = f'{t}: شرح عربي خطوة بخطوة. {CTA}'
    return hook, body

def main():
    csv_path, outdir = sys.argv[1], sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    rows = list(csv.DictReader(open(csv_path, encoding='utf-8')))  # optional column: claims (human-verified only)
    lines = ['# حزمة مسودات الكتالوج — مسودات بانتظار المراجعة البشرية — مولدة أوتوماتيك من الكتالوج',
             'القواعد: بلا أسعار، بلا وعود، أرقام عربية، CTA واتساب (رقمك). خانة claims في الكتالوج: مراجعة يدوية قبل الاعتماد (مصدر مؤكد، بلا وعود نتائج، أرقام عربية). أي تفصيلة من عنوان المنتج تحتاج تحقق من الملف المباع قبل النشر.', '']
    for i, r in enumerate(rows, 1):
        name, kind = r['product'].strip(), None
        kind = classify(name)
        title = clean_title(name)
        c1, c2 = PALETTES[kind]
        badge, hook_img = BADGES[kind], HOOKS[kind]
        out_png = os.path.join(outdir, f'card-{i:02d}-{kind}.png')
        subprocess.run(['python3', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cardgen.py'),
                        '--name', title, '--badge', badge, '--hook', hook_img,
                        '--out', out_png, '--c1', c1, '--c2', c2, '--allow-digits'], check=True)
        hook, body = caption_for(name, kind)
        claims = (r.get('claims') or '').strip().translate(AR_DIGITS)  # أرقام عربية إجباري
        if claims:
            body = body.rstrip() + ' ' + claims
        lines.append(f'## {i}) {title}')
        lines.append(f'هوك: {hook}')
        lines.append(f'كابشن: {body}')
        lines.append(f'كارت: {os.path.basename(out_png)}')
        lines.append('')
    with open(os.path.join(outdir, 'captions-draft.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    print(f'done: {len(rows)} products -> {outdir}')

if __name__ == '__main__':
    main()
