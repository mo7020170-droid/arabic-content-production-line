#!/usr/bin/env python3
"""template_pack.py — من قالب منشوري لحزمة مسودات: كارت + كابشن جاهزين للمراجعة.

بيقرا assets/templates/<id>/fields.json (العنوان، السطر التوضيحي، التصنيف، ألوان القالب)
وبيشغّل cardgen.py بنفس ألوان القالب، ويكتب كابشن مسودة: بلا أسعار، أرقام عربية، ٣ هاشتاجات.

الاستخدام:
  CTA_PHONE=201000000000 python3 template_pack.py <template_dir> <outdir>
  CTA_PHONE=201000000000 python3 template_pack.py --all <templates_root> <outdir>

المخرجات: card.png + caption.txt + pack.md جوه <outdir>
"""
import argparse
import json
import os
import re
import subprocess
import sys

import template_names

HERE = os.path.dirname(os.path.abspath(__file__))
HASHTAGS = '#منشوري #قوالب_سوشيال #تصميم_بوستات'
APP_LINK = 'https://qalbi-dev-v3.surge.sh'
# Promo cards carry the app's own CTA text and NEVER a phone number:
# a number burned into a public image gets scraped and reused.
DEFAULT_CTA = 'عايزنا نعملها لك'
PRICE_WORDS = re.compile(r'(جنيه|ج\.م|EGP|سعر|أسعار|اسعار|خصم|تخفيض)')


def _hex(rgb):
    return '#%02x%02x%02x' % tuple(rgb[:3])


def load_template(template_dir):
    """Read one منشوري template folder into the fields this pack needs."""
    with open(os.path.join(template_dir, 'fields.json'), encoding='utf-8') as f:
        d = json.load(f)
    st = d.get('sample_text', {})
    colors = d.get('colors', {})
    return {
        'id': os.path.basename(os.path.normpath(template_dir)),
        'headline': (st.get('headline') or '').strip(),
        'subline': (st.get('subline') or '').strip(),
        'cta': (st.get('cta') or '').strip(),
        # one canonical name per category, so the badge reads the same on every card
        'category': template_names.canonical_category(d.get('category') or '') or (d.get('category') or '').strip(),
        'accent': _hex(colors.get('accent', [196, 40, 40])),
        'ink': _hex(colors.get('ink', [60, 25, 15])),
    }


def card_inputs(t):
    """Card text + colours for cardgen: the template's own wording and palette."""
    return {
        'name': t['headline'],
        'badge': t['category'],
        'hook': t['subline'],
        'c1': t['accent'],
        'c2': t['ink'],
    }


def caption(t):
    """Draft caption: no prices, no promises, Arabic digits, three hashtags."""
    hook = t['subline'] or t['headline']
    body = (f"قالب «{t['headline']}» في منشوري — "
            'بدّل الكلام والصورة على قالبك وحمّل البوست جاهز.')
    # A subline that talks about price/discount would trip caption_lint; the caption
    # never carries prices, so drop the hook line instead of shipping a flagged caption.
    if PRICE_WORDS.search(hook):
        hook = ''
    return hook, body, HASHTAGS


def build(template_dir, outdir, size='1080x1350', logo=None, brand='منشوري', cta_pad=0, center_bias=0.25):
    t = load_template(template_dir)
    os.makedirs(outdir, exist_ok=True)
    ci = card_inputs(t)
    card = os.path.join(outdir, 'card.png')
    env = dict(os.environ)
    env['CTA_TEXT'] = DEFAULT_CTA  # override any CTA_PHONE in the environment
    cmd = [sys.executable, os.path.join(HERE, 'cardgen.py'),
           '--name', ci['name'], '--badge', ci['badge'], '--hook', ci['hook'],
           '--out', card, '--c1', ci['c1'], '--c2', ci['c2'], '--size', size,
           '--cta-pad', str(cta_pad), '--center-bias', str(center_bias)]
    if brand:
        cmd += ['--brand', brand]
    if logo:
        cmd += ['--logo', logo]
    subprocess.run(cmd, check=True, env=env)
    hook, body, tags = caption(t)
    with open(os.path.join(outdir, 'caption.txt'), 'w', encoding='utf-8') as f:
        f.write((f'{hook}.\n\n' if hook else '') + f'{body} {tags}\n')
    with open(os.path.join(outdir, 'pack.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join([
            f'# {t["id"]} — {t["headline"]}',
            '',
            f'- التصنيف: {t["category"]}',
            f'- الكارت: card.png ({ci["c1"]} / {ci["c2"]})',
            f'- هوك: {hook}',
            f'- كابشن: {body} {tags}',
            f'- لينك التطبيق (مش جوه الكابشن): {APP_LINK}',
            '',
            'مسودة للمراجعة البشرية قبل النشر.',
        ]) + '\n')
    print(f'built {t["id"]} -> {outdir}')
    return outdir


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('source', help='template dir, or templates root with --all')
    ap.add_argument('outdir')
    ap.add_argument('--all', action='store_true', help='every template folder under source')
    ap.add_argument('--size', default='1080x1350', help='card size WxH (e.g. 1080x1350 post, 1080x1920 story)')
    ap.add_argument('--logo', default=None, help='brand logo png drawn as a circle at the top of the card')
    ap.add_argument('--brand', default='منشوري', help='app name next to the logo (empty string = no brand row)')
    ap.add_argument('--cta-pad', type=int, default=0, help='raise the CTA strip off the bottom edge (story reply bar)')
    ap.add_argument('--center-bias', type=float, default=0.25, help='0 = text under the badge, 0.5 = centred (use for stories)')
    a = ap.parse_args()
    if a.all:
        ids = sorted(d for d in os.listdir(a.source)
                     if os.path.isfile(os.path.join(a.source, d, 'fields.json')))
        for i in ids:
            build(os.path.join(a.source, i), os.path.join(a.outdir, i), a.size,
                  logo=a.logo, brand=a.brand, cta_pad=a.cta_pad, center_bias=a.center_bias)
        print(f'done: {len(ids)} templates -> {a.outdir}')
    else:
        build(a.source, a.outdir, a.size, logo=a.logo, brand=a.brand, cta_pad=a.cta_pad, center_bias=a.center_bias)


if __name__ == '__main__':
    main()
