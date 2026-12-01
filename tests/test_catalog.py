import csv, importlib, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('CTA_PHONE', '01XXXXXXXXX')
bcp = importlib.import_module('build_catalog_pack')

def test_classify():
    assert bcp.classify('كتاب تلوين للأطفال') == 'coloring'
    assert bcp.classify('بنك برومبتات بالعربي') == 'prompts'
    assert bcp.classify('كورس مونتاج') == 'course'

def test_clean_title_keeps_arabic_part_and_arabic_digits():
    t = bcp.clean_title('Coloring Book | كتاب تلوين ٢٠ رسمة')
    assert 'Coloring' not in t and 'تلوين' in t

def test_clean_title_converts_latin_digits():
    assert '٢٠' in bcp.clean_title('كتاب تلوين 20 رسمة')

def test_caption_has_no_price_and_has_cta():
    for kind in ('coloring', 'prompts', 'course'):
        hook, body = bcp.caption_for('كتاب تلوين تجريبي', kind)
        assert hook and 'اطلبه واتساب' in body
        assert 'جنيه' not in body and 'EGP' not in body

def test_sample_catalog_columns_and_placeholder_urls():
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sample_catalog.csv')
    rows = list(csv.DictReader(open(path, encoding='utf-8')))
    assert rows and set(rows[0]) >= {'url', 'product', 'price_egp'}
    assert all(r['url'].startswith('https://example.com/') for r in rows)

def test_every_kind_has_palette_badge_and_hook():
    kinds = set(bcp.PALETTES)
    assert kinds == set(bcp.BADGES) == set(bcp.HOOKS)
    for kind in kinds:
        hook, body = bcp.caption_for('منتج تجريبي', kind)
        assert hook and body
