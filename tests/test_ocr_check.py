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
    ([('Call us now', 80), ('01220340676', 90)], 'digits'),
    ([('Offer', 80), ('250 EGP today', 90)], 'currency'),
    ([('Visit', 80), ('www.example.com', 80)], 'url'),
    ([('Sale', 80), ('50% off', 100)], 'percent'),
])
def test_planted_text_is_caught(tmp_path, lines, kind):
    p = tmp_path / 'c.png'; card(p, lines)
    assert kind in [k for k, _ in ocr_check.scan(str(p))[0]]


def test_clean_card_exits_zero_and_never_prints_pass(tmp_path, capsys):
    p = tmp_path / 'c.png'; card(p, [('Welcome to the shop', 80), ('Fresh and simple', 80)])
    assert ocr_check.main([str(p)]) == 0
    out = capsys.readouterr().out
    assert 'PASS' not in out and 'NO-SIGNALS-FOUND' in out


def test_signal_exit_one(tmp_path):
    p = tmp_path / 'c.png'; card(p, [('Call', 80), ('01220340676', 90)])
    assert ocr_check.main([str(p)]) == 1


def test_empty_dir_and_unsupported_only_are_not_zero(tmp_path, capsys):
    assert ocr_check.main([str(tmp_path)]) == 2
    (tmp_path / 'a.webp').write_bytes(b'RIFFxxxx')
    assert ocr_check.main([str(tmp_path)]) == 2
    assert 'SKIPPED a.webp' in capsys.readouterr().out
    assert ocr_check.main([str(tmp_path / 'nope')]) == 2


def test_corrupt_image_does_not_stop_the_folder(tmp_path, capsys):
    (tmp_path / 'a_bad.png').write_bytes(b'not an image at all')
    card(tmp_path / 'b_ok.png', [('Call', 80), ('01220340676', 90)])
    rc = ocr_check.main([str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 1 and 'UNREADABLE a_bad.png' in out and 'SIGNALS-FOUND b_ok.png' in out


def test_corrupt_plus_clean_is_two_not_zero(tmp_path):
    (tmp_path / 'a_bad.png').write_bytes(b'junk')
    card(tmp_path / 'b_ok.png', [('Welcome', 80), ('Fresh', 80)])
    assert ocr_check.main([str(tmp_path)]) == 2


def test_bare_two_digit_number_is_a_documented_gap(tmp_path):
    p = tmp_path / 'c.png'; card(p, [('Only', 80), ('99', 120)])
    assert ocr_check.scan(str(p))[0] == []


def test_sale_style_words_next_to_numbers_are_not_currency():
    rx = dict(ocr_check.PATTERNS)['currency']
    for t in ['Big sale\n50% off', 'style 20', 'sample 5', 'smile 3', 'file 7']:
        assert not rx.search(t)
    for t in ['250 EGP', 'EGP 250', '50 LE', '$5', '50 USD']:
        assert rx.search(t)


def test_currency_does_not_cross_lines():
    rx = dict(ocr_check.PATTERNS)['currency']
    assert not rx.search('EGP\n250')


def test_big_sale_50_off_card_has_no_currency_false_alarm(tmp_path):
    p = tmp_path / 'c.png'; card(p, [('Big sale', 90), ('50% off', 100)])
    kinds = [k for k, _ in ocr_check.scan(str(p))[0]]
    assert 'currency' not in kinds and 'percent' in kinds


def test_lowercase_le_after_number_only():
    rx = [r for k, r in ocr_check.PATTERNS if k == "currency"][0]
    assert rx.search('250 le') and rx.search('250le')
    assert not rx.search('le 250') and not rx.search('50 sale') and not rx.search('2 style')


def test_le_match_shows_whole_number():
    rx = [r for k, r in ocr_check.PATTERNS if k == "currency"][0]
    assert rx.search('Total 250 le').group(0) == '250 le'


def test_text_files_in_folder_do_not_flip_exit_code(tmp_path, capsys):
    # قبل الإصلاح: caption.txt / pack.md جنب الكروت كانوا بيخلّوا الكود 2 كل مرة
    card(tmp_path / 'c.png', [('Welcome to the shop', 80), ('Fresh and simple', 80)])
    (tmp_path / 'caption.txt').write_text('x', encoding='utf-8'); (tmp_path / 'pack.md').write_text('y', encoding='utf-8')
    assert ocr_check.main([str(tmp_path)]) == 0
    assert 'NOT-IMAGE caption.txt' in capsys.readouterr().out


def test_unsupported_image_format_still_exit_two_even_with_text_files(tmp_path):
    card(tmp_path / 'c.png', [('Welcome to the shop', 80), ('Fresh and simple', 80)])
    (tmp_path / 'caption.txt').write_text('x', encoding='utf-8'); (tmp_path / 'a.webp').write_bytes(b'x')
    assert ocr_check.main([str(tmp_path)]) == 2
