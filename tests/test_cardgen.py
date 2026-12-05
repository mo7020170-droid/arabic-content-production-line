import ast
import json
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV = dict(os.environ, CTA_PHONE='201000000000')
ENV.pop('CTA_TEXT', None)


def run(args, env=None):
    return subprocess.run([sys.executable, os.path.join(HERE, 'cardgen.py')] + args, capture_output=True, text=True, env=env or ENV, cwd=HERE)


def spec(tmp_path, d, name='s.json'):
    p = tmp_path / name
    p.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8')
    return str(p)


BASE = {'title': 'قهوة الصبح', 'line2': 'ابدأ يومك صح', 'badge': 'مشروبات', 'kind': 'cover'}
PROMO = dict(ENV, CTA_TEXT='حمّل التطبيق')


def test_no_text_drawn_outside_T():
    tree = ast.parse(open(os.path.join(HERE, 'cardgen.py'), encoding='utf-8').read())
    bad = []
    for fn in ast.walk(tree):
        if isinstance(fn, ast.FunctionDef):
            for n in ast.walk(fn):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == 'text' and fn.name != 'T':
                    bad.append((fn.name, n.lineno))
    assert bad == []


def test_flag_and_card_mode_give_identical_png(tmp_path):
    a = tmp_path / 'a.png'; b = tmp_path / 'b.png'
    assert run(['--name', 'قهوة الصبح', '--badge', 'مشروبات', '--hook', 'ابدأ يومك صح', '--out', str(a)], PROMO).returncode == 0
    assert run(['--card', spec(tmp_path, BASE), '--out', str(b)], PROMO).returncode == 0
    assert a.read_bytes() == b.read_bytes()


def test_card_json_written_and_passes_text_check(tmp_path):
    out = tmp_path / 'c.png'
    r = run(['--card', spec(tmp_path, BASE), '--out', str(out)], PROMO)
    assert r.returncode == 0, r.stderr
    cj = json.loads((tmp_path / 'c.json').read_text(encoding='utf-8'))
    assert cj['name'] == 'قهوة الصبح' and cj['hook'] == 'ابدأ يومك صح' and cj['kind'] == 'cover' and len(cj['text_sha256']) == 64
    t = subprocess.run([sys.executable, os.path.join(HERE, 'text_check.py'), '--card', str(tmp_path / 'c.json')], capture_output=True, text=True)
    assert t.returncode == 0, t.stdout + t.stderr


def test_digit_in_body_rejected_and_nothing_written(tmp_path):
    out = tmp_path / 'x.png'
    r = run(['--card', spec(tmp_path, dict(BASE, title='عرض ٥٠ جنيه')), '--out', str(out)], PROMO)
    assert r.returncode != 0 and 'text_check' in r.stderr
    assert not out.exists() and not (tmp_path / 'x.json').exists()


def test_latin_digit_also_rejected_after_ard(tmp_path):
    r = run(['--name', 'قهوة 5', '--badge', 'ب', '--hook', 'ه', '--out', str(tmp_path / 'y.png')], PROMO)
    assert r.returncode != 0 and not (tmp_path / 'y.png').exists()


def test_unknown_spec_key_rejected(tmp_path):
    r = run(['--card', spec(tmp_path, dict(BASE, secret='x')), '--out', str(tmp_path / 'z.png')], PROMO)
    assert r.returncode != 0 and 'secret' in r.stderr


def test_card_with_flags_rejected(tmp_path):
    r = run(['--card', spec(tmp_path, BASE), '--name', 'x', '--out', str(tmp_path / 'z.png')], PROMO)
    assert r.returncode != 0 and 'المصدر الوحيد' in r.stderr


def test_time_chip_needs_expected_and_must_match(tmp_path):
    d = dict(BASE, time_chip='٣:١٠ ص')
    out = tmp_path / 't.png'
    assert run(['--card', spec(tmp_path, d), '--out', str(out)], PROMO).returncode != 0          # بدون expect
    ex = spec(tmp_path, {'time_chip': '٣:١١ ص'}, 'e1.json')
    assert run(['--card', spec(tmp_path, d), '--expect', ex, '--out', str(out)], PROMO).returncode != 0   # مختلف
    assert not out.exists()
    ex = spec(tmp_path, {'time_chip': '٣:١٠ ص'}, 'e2.json')
    r = run(['--card', spec(tmp_path, d), '--expect', ex, '--out', str(out)], PROMO)
    assert r.returncode == 0, r.stderr
    assert json.loads((tmp_path / 't.json').read_text(encoding='utf-8'))['time_chip'] == '٣:١٠ ص'


def test_episode_drawn_and_in_json(tmp_path):
    out = tmp_path / 'e.png'
    ex = spec(tmp_path, {'episode': 'ح٩', 'time_chip': '٣:١٠ ص'}, 'ex.json')
    r = run(['--card', spec(tmp_path, dict(BASE, episode='ح٩', time_chip='٣:١٠ ص')), '--expect', ex, '--out', str(out)], PROMO)
    assert r.returncode == 0, r.stderr
    cj = json.loads((tmp_path / 'e.json').read_text(encoding='utf-8'))
    assert cj['episode'] == 'ح٩'


def test_order_card_phone_is_declared_and_matches_constant(tmp_path):
    out = tmp_path / 'o.png'
    r = run(['--card', spec(tmp_path, BASE), '--out', str(out)])           # بدون CTA_TEXT: كارت طلب بالرقم
    assert r.returncode == 0, r.stderr
    cj = json.loads((tmp_path / 'o.json').read_text(encoding='utf-8'))
    assert cj['cta_phone'] == '٢٠١٠٠٠٠٠٠٠٠٠' and cj['cta_phone'] in cj['cta']


def test_other_number_in_cta_rejected(tmp_path):
    r = run(['--card', spec(tmp_path, dict(BASE, cta='اطلب على ٠١٢٣٤٥٦٧٨٩١')), '--out', str(tmp_path / 'n.png')], PROMO)
    assert r.returncode != 0 and not (tmp_path / 'n.png').exists()


def test_long_name_wraps_and_drawn_text_equals_source(tmp_path):
    long_name = 'قهوة الصبح المحمصة على مهل بحبوب مختارة من أجود المزارع'
    r = run(['--card', spec(tmp_path, dict(BASE, title=long_name)), '--out', str(tmp_path / 'w.png')], PROMO)
    assert r.returncode == 0, r.stderr
    assert json.loads((tmp_path / 'w.json').read_text(encoding='utf-8'))['name'] == long_name


def test_drawn_mismatch_is_caught(monkeypatch, tmp_path):
    sys.path.insert(0, HERE)
    os.environ['CTA_PHONE'] = '201000000000'
    import importlib
    cg = importlib.import_module('cardgen')
    card = {'name': 'اسم', 'badge': 'ب', 'hook': 'ه', 'cta': 'ج'}
    class A: out = str(tmp_path / 'm.png'); photo = None; logo = None
    cg.DRAWN.clear()
    cg.DRAWN.extend([('name', 'اسم'), ('badge', 'ب'), ('hook', 'ه'), ('cta', 'ج'), ('secret', '٥٥٥')])
    with pytest.raises(SystemExit):
        cg.write_card_json(A, card, {}, False, 1080, 1350)             # نص بحقل مش في card
    cg.DRAWN.clear()
    cg.DRAWN.extend([('name', 'اسم تاني'), ('badge', 'ب'), ('hook', 'ه'), ('cta', 'ج')])
    with pytest.raises(SystemExit):
        cg.write_card_json(A, card, {}, False, 1080, 1350)             # نص مختلف عن الحقل
    cg.DRAWN.clear()
    cg.DRAWN.extend([('name', 'اسم'), ('badge', 'ب'), ('hook', 'ه')])
    with pytest.raises(SystemExit):
        cg.write_card_json(A, card, {}, False, 1080, 1350)             # حقل بلا رسم


def test_chip_row_is_centred_and_58px_above_bar(tmp_path):
    from PIL import Image, ImageChops
    ex = spec(tmp_path, {'episode': 'ح٩', 'time_chip': '٣:١٠ ص'}, 'ex.json')
    with_chip = tmp_path / 'w.png'; without = tmp_path / 'o.png'
    assert run(['--card', spec(tmp_path, dict(BASE, episode='ح٩', time_chip='٣:١٠ ص')), '--expect', ex, '--out', str(with_chip)], PROMO).returncode == 0
    assert run(['--card', spec(tmp_path, BASE, 'b.json'), '--out', str(without)], PROMO).returncode == 0
    a, b = Image.open(with_chip).convert('RGB'), Image.open(without).convert('RGB')
    bb = ImageChops.difference(a, b).getbbox()
    assert abs((bb[0] + bb[2]) / 2 - a.width / 2) <= 1.0
    W, H = a.size
    y = H - 1
    # حلقتين محدودتين: لو الكارت اتغير والمسح ما لقيش حاجة، الاختبار يفشل بدل ما يهنّج أو يطلع IndexError
    while y > 0 and sum(a.getpixel((W // 2 - 300, y))) <= 700:
        y -= 1
    assert y > 0, 'ما لقيتش بار فاتح تحت صف الشيب'
    while y > 0 and sum(a.getpixel((W // 2 - 300, y))) > 700:
        y -= 1
    assert y > 0, 'ما لقيتش حافة صف الشيب'
    assert abs((y + 1) - bb[3] - 58) <= 2


def test_photo_box_does_not_overlap_chip_row(tmp_path):
    from PIL import Image, ImageChops
    photo = tmp_path / 'p.png'; Image.new('RGB', (900, 1600), (30, 30, 30)).save(photo)
    ex = spec(tmp_path, {'episode': 'ح٩', 'time_chip': '٣:١٠ ص'}, 'ex.json')
    chip_spec = spec(tmp_path, dict(BASE, episode='ح٩', time_chip='٣:١٠ ص'), 'c.json')
    plain_spec = spec(tmp_path, BASE, 'b.json')
    c0, p0, cp = tmp_path / 'c0.png', tmp_path / 'p0.png', tmp_path / 'cp.png'
    assert run(['--card', chip_spec, '--expect', ex, '--out', str(c0)], PROMO).returncode == 0       # صف من غير صورة
    assert run(['--card', plain_spec, '--out', str(p0)], PROMO).returncode == 0
    assert run(['--card', chip_spec, '--expect', ex, '--photo', str(photo), '--out', str(cp)], PROMO).returncode == 0
    chip = ImageChops.difference(Image.open(c0).convert('RGB'), Image.open(p0).convert('RGB')).getbbox()   # مكان الصف
    a = Image.open(cp).convert('RGB')
    region = [a.getpixel((x, y)) for y in range(chip[1] - 4, chip[3] + 4) for x in range(chip[0] - 4, chip[2] + 4)]
    assert not any(sum(px) >= 750 for px in region), 'الصورة بتركب على صف الحلقة/الساعة'
