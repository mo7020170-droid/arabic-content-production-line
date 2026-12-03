#!/usr/bin/env python3
"""template_names.py — أسماء التصنيفات والعناوين بشكل واحد في كل القوالب.

المشكلة: كل قالب كان بيكتب تصنيفه بطريقته. «عروض» في قالب و«عروض وخصومات» في قالب،
فالكارت بيطلع بشريط فئة مختلف من قالب لقالب، والقارئ بيحس إنهم من مكانين مختلفين.
الملف ده بقى المصدر الوحيد للأسماء: قايمة تصنيفات معتمدة، ومرادفات بترجع للأصل.

الاستخدام:
  python3 template_names.py --check assets/templates   # يعرض اللي محتاج توحيد، ويرجع 1 لو فيه
  python3 template_names.py --fix   assets/templates   # يصلح fields.json ويكتب التغييرات
"""
import argparse
import json
import os
import re
import sys

# الأسماء المعتمدة. أي تصنيف جديد يتكتب هنا الأول، وبعدها يستخدم في القوالب.
CANONICAL_CATEGORIES = [
    'مطاعم وكافيهات',
    'تجميل وصالونات',
    'خدمات منزلية وتنظيف',
    'جيم ولياقة',
    'عروض وخصومات',
]

# مرادفات شائعة بترجع للاسم المعتمد (المفاتيح مكتوبة بعد التنظيف).
VARIANTS = {
    'عروض': 'عروض وخصومات',
    'خصومات': 'عروض وخصومات',
    'عروض وتخفيضات': 'عروض وخصومات',
    'تخفيضات': 'عروض وخصومات',
    'عروض و خصومات': 'عروض وخصومات',
    'مطاعم': 'مطاعم وكافيهات',
    'كافيهات': 'مطاعم وكافيهات',
    'تجميل': 'تجميل وصالونات',
    'صالونات': 'تجميل وصالونات',
    'خدمات منزلية': 'خدمات منزلية وتنظيف',
    'تنظيف': 'خدمات منزلية وتنظيف',
    'جيم': 'جيم ولياقة',
    'لياقة': 'جيم ولياقة',
}

_TATWEEL = '\u0640'   # ـ
_SHADDA = '\u0651'    # ّ
_SPACES = re.compile(r'\s+')


def normalize(text):
    """التنظيف الآمن فقط: شيل التطويل والشدة، وظبط المسافات. مش بنلمس أي حرف تاني."""
    if not text:
        return ''
    out = text.replace(_TATWEEL, '').replace(_SHADDA, '')
    return _SPACES.sub(' ', out).strip()


def canonical_category(raw):
    """اسم التصنيف المعتمد، أو None لو التصنيف مش في القايمة (يتضاف الأول)."""
    norm = normalize(raw)
    if norm in CANONICAL_CATEGORIES:
        return norm
    return VARIANTS.get(norm)


def canonical_headline(raw):
    """العنوان بعد التنظيف الآمن (تطويل/شدة/مسافات)."""
    return normalize(raw)


def load_fields(template_dir):
    path = os.path.join(template_dir, 'fields.json')
    with open(path, encoding='utf-8') as f:
        return path, json.load(f)


def save_fields(path, data):
    """نفس تنسيق الملفات الموجودة: indent=1 وعربي من غير هروب."""
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write('\n')


def template_dirs(root):
    return sorted(os.path.join(root, d) for d in os.listdir(root)
                  if os.path.isfile(os.path.join(root, d, 'fields.json')))


def inspect(template_dir):
    """الفروق في قالب واحد: (تصنيف، عنوان) كل واحد (الحالي، المعتمد) أو None."""
    _, d = load_fields(template_dir)
    cat = d.get('category', '')
    head = (d.get('sample_text') or {}).get('headline', '')
    cat_fix = canonical_category(cat)
    head_fix = canonical_headline(head)
    return {
        'id': os.path.basename(os.path.normpath(template_dir)),
        'category': (cat, cat_fix),
        'headline': (head, head_fix),
    }


def run(root, fix=False):
    changed, unknown = [], []
    for tdir in template_dirs(root):
        info = inspect(tdir)
        cat_now, cat_ok = info['category']
        head_now, head_ok = info['headline']
        if cat_ok is None:
            unknown.append((info['id'], cat_now))
            continue
        if cat_now != cat_ok or head_now != head_ok:
            changed.append((info['id'], cat_now, cat_ok, head_now, head_ok))
            if fix:
                path, d = load_fields(tdir)
                d['category'] = cat_ok
                st = d.setdefault('sample_text', {})
                if 'headline' in st:
                    st['headline'] = head_ok
                save_fields(path, d)

    for tid, cat_now, cat_ok, head_now, head_ok in changed:
        bits = []
        if cat_now != cat_ok:
            bits.append(f'التصنيف: «{cat_now}» ← «{cat_ok}»')
        if head_now != head_ok:
            bits.append(f'العنوان: «{head_now}» ← «{head_ok}»')
        print(('fixed ' if fix else 'needs fix ') + tid + ' — ' + '، '.join(bits))
    for tid, cat_now in unknown:
        print(f'unknown {tid} — تصنيف «{cat_now}» مش في القايمة المعتمدة، ضيفه في CANONICAL_CATEGORIES')

    if not changed and not unknown:
        print('كل الأسماء موحدة ✓')
        return 0
    if fix and not unknown:
        print(f'اتوحد {len(changed)} قالب ✓')
        return 0
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root', help='مجلد القوالب (اللي جواه fields.json في كل قالب)')
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--check', action='store_true', help='يعرض الاختلافات بس')
    g.add_argument('--fix', action='store_true', help='يصلح fields.json')
    a = ap.parse_args()
    return run(a.root, fix=a.fix)


if __name__ == '__main__':
    sys.exit(main())
