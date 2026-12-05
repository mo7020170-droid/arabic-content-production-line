import shutil

import pytest
from PIL import Image, ImageDraw, ImageFont

import ocr_check

pytestmark = pytest.mark.skipif(not shutil.which('tesseract'), reason='no tesseract')
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'


def card(path, lines):
    im = Image.new('RGB', (1080, 1350), (250, 240, 225))
    d = ImageDraw.Draw(im); y = 300
    for t, sz in lines:
        d.text((100, y), t, font=ImageFont.truetype(FONT, sz), fill=(40, 30, 20)); y += sz + 60
    im.save(path)


@pytest.mark.parametrize('lines,kind', [
    ([('Call us now', 80), ('01220340676', 90)], 'latin_digits'),
    ([('Offer', 80), ('250 EGP today', 90)], 'currency'),
    ([('Visit', 80), ('www.example.com', 80)], 'url'),
])
def test_planted_text_is_caught(tmp_path, lines, kind):
    p = tmp_path / 'c.png'; card(p, lines)
    found, _ = ocr_check.scan(str(p))
    assert kind in [k for k, _ in found]


def test_clean_card_passes(tmp_path):
    p = tmp_path / 'c.png'; card(p, [('Welcome to the shop', 80), ('Fresh and simple', 80)])
    assert ocr_check.scan(str(p))[0] == []


def test_main_exit_codes(tmp_path):
    p = tmp_path / 'c.png'; card(p, [('Call', 80), ('01220340676', 90)])
    assert ocr_check.main([str(p)]) == 1


def test_arabic_digits_are_a_known_gap(tmp_path):
    """توثيق حد: الأرقام العربية-الهندية مش مقروءة (مفيش نموذج عربي). لو الاختبار ده فشل يبقى الحد اتحسّن."""
    p = tmp_path / 'c.png'; card(p, [('Call', 80), ('\u0660\u0661\u0662\u0662\u0660\u0663', 90)])
    assert ocr_check.scan(str(p))[0] == []
