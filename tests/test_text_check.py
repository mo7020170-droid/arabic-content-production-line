import pytest

import text_check as tc


@pytest.mark.parametrize('s,kind', [
    ('اتصل ٠١٢٢٠٣٤٠٦٧٦', 'digit'),
    ('call 01220340676', 'digit'),
    ('الساعة ٢:٤٢', 'digit'),
    ('خصم ۵۰٪', 'percent'),
    ('50% off', 'percent'),
    ('عرض ١٢٣', 'digit'),
    ('٩٩', 'digit'),
    ('only $', 'currency'),
    ('السعر خمسين جنيه', 'currency'),
    ('250 EGP', 'currency'),
    ('زوروا www.shop', 'url'),
    ('https://x.y', 'url'),
    ('تابعنا @shop_eg', 'handle'),
    ('１２３', 'digit'),
    ('ab\u200bc', 'hidden'),
    ('x\u202ey', 'hidden'),
])
def test_signals_caught(s, kind):
    assert kind in [k for k, _ in tc.check_text(s)]


@pytest.mark.parametrize('s', ['حكاية كل ليلة', 'الطريق إلى الله', 'Fresh and simple', 'سورة التكاثر', ''])
def test_clean_text_has_no_signals(s):
    assert tc.check_text(s) == []


def test_cli_exit_codes(tmp_path, capsys):
    ok = tmp_path / 'ok.txt'; ok.write_text('حكاية\nقصة جميلة\n', encoding='utf-8')
    bad = tmp_path / 'bad.txt'; bad.write_text('حكاية\nالساعة ٢:٤٢\n', encoding='utf-8')
    assert tc.main([str(ok)]) == 0
    assert tc.main([str(bad)]) == 1
    assert 'FOUND' in capsys.readouterr().out


def test_nothing_checked_is_not_zero(tmp_path):
    e = tmp_path / 'e.txt'; e.write_text('\n  \n', encoding='utf-8')
    assert tc.main([str(e)]) == 2
    assert tc.main([str(tmp_path / 'missing.txt')]) == 2
    b = tmp_path / 'b.txt'; b.write_bytes(b'\xff\xfe\xfa')
    assert tc.main([str(b)]) == 2


def test_csv_columns(tmp_path):
    c = tmp_path / 'c.csv'; c.write_text('title,sub\nحكاية,قصة\nعرض,"٥٠ جنيه"\n', encoding='utf-8')
    assert tc.main(['--csv', str(c), '--col', 'title', '--col', 'sub']) == 1
    with pytest.raises(SystemExit):
        tc.main(['--csv', str(c), '--col', 'nope'])
