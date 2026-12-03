import json
import os

import template_names


def write_template(root, name, category, headline):
    d = os.path.join(root, name)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, 'fields.json'), 'w', encoding='utf-8') as f:
        json.dump({'category': category, 'sample_text': {'headline': headline}}, f, ensure_ascii=False, indent=1)
    return d


def test_normalize_strips_tatweel_and_shadda():
    assert template_names.normalize('قوّة') == 'قوة'
    assert template_names.normalize('عـــروض') == 'عروض'
    assert template_names.normalize('  عروض   وخصومات ') == 'عروض وخصومات'


def test_canonical_category_maps_variants():
    assert template_names.canonical_category('عروض') == 'عروض وخصومات'
    assert template_names.canonical_category('عروض وخصومات') == 'عروض وخصومات'
    assert template_names.canonical_category('جيم') == 'جيم ولياقة'


def test_canonical_category_unknown_is_none():
    assert template_names.canonical_category('حاجة مش معروفة') is None


def test_check_finds_and_fix_rewrites(tmp_path):
    root = str(tmp_path)
    write_template(root, 'a', 'عروض', 'عروض نهاية الأسبوع')
    write_template(root, 'b', 'قوّة وإصرار' and 'جيم ولياقة', 'قوّة وإصرار')

    assert template_names.run(root) == 1
    assert template_names.run(root, fix=True) == 0
    assert template_names.run(root) == 0

    with open(os.path.join(root, 'a', 'fields.json'), encoding='utf-8') as f:
        fixed = json.load(f)
    assert fixed['category'] == 'عروض وخصومات'
    with open(os.path.join(root, 'b', 'fields.json'), encoding='utf-8') as f:
        assert json.load(f)['sample_text']['headline'] == 'قوة وإصرار'


def test_unknown_category_blocks_fix(tmp_path):
    root = str(tmp_path)
    write_template(root, 'x', 'تصنيف جديد', 'عنوان')
    assert template_names.run(root, fix=True) == 1
