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


# ---- النطاق: الحقول المعلنة والحرفيات المسموحة (قرار ريم) ----
def test_approved_cover_text_is_clean_with_declared_literals():
    assert tc.check_text('الساعة ٣:١٠ ص', allow=['٣:١٠ ص']) == []
    assert tc.check_text('ح٩', allow=['ح٩']) == []
    assert tc.check_text('الساعة ٣:١٠ ص') != [] and tc.check_text('ح٩') != []


def test_digits_outside_the_allowed_literal_still_fail():
    assert ('digit', '٥') in tc.check_text('ح٩ و٥٠٠', allow=['ح٩'])


CARD = {'title': 'حكاية كل ليلة', 'line2': 'الساعة ٣:١٠ ص', 'kind': 'cover', 'time_chip': '٣:١٠ ص', 'episode': 'ح٩', 'cta': 'تابعنا'}


def test_card_with_matching_declared_fields_is_clean():
    card = dict(CARD, title='ح٩ حكاية')
    assert tc.check_card(card, {'time_chip': '٣:١٠ ص', 'episode': 'ح٩'}) == []


def test_declared_time_that_differs_from_script_is_rejected():
    f = tc.check_card(CARD, {'time_chip': '٣:١١ ص', 'episode': 'ح٩'})
    assert 'declared_mismatch' in [k for k, _ in f]


def test_declared_field_without_expected_is_rejected():
    assert 'declared_unverified' in [k for k, _ in tc.check_card(CARD, {'episode': 'ح٩'})]
    assert 'declared_unverified' in [k for k, _ in tc.check_card(CARD, {})]


def test_unknown_field_rejected_and_meta_allowed():
    f = tc.check_card({'title': 'حكاية', 'secret': '٥٥٥'}, {})
    assert ('unknown_field', 'secret') in f
    assert tc.check_card({'title': 'حكاية', 'hash': 'sha256:ab', 'schema': 1}, {}) == []


def test_body_digit_not_covered_by_declared_still_fails():
    f = tc.check_card({'title': 'عرض ٥٠٠', 'time_chip': '٣:١٠ ص'}, {'time_chip': '٣:١٠ ص'})
    assert 'digit' in [k for k, _ in f]


def test_declared_value_with_url_is_still_flagged():
    f = tc.check_card({'time_chip': 'www.x.com'}, {'time_chip': 'www.x.com'})
    assert 'url' in [k for k, _ in f]


def test_functions_return_lists_cli_returns_ints(tmp_path):
    assert isinstance(tc.check_text('حكاية'), list) and isinstance(tc.check_card({}, {}), list)
    c = tmp_path / 'c.json'; e = tmp_path / 'e.json'
    c.write_text('{"title": "حكاية", "time_chip": "٣:١٠ ص"}', encoding='utf-8'); e.write_text('{"time_chip": "٣:١٠ ص"}', encoding='utf-8')
    assert tc.main(['--card', str(c), '--expect', str(e)]) == 0
    e.write_text('{"time_chip": "٣:١١ ص"}', encoding='utf-8')
    assert tc.main(['--card', str(c), '--expect', str(e)]) == 1
    assert tc.main(['--card', str(tmp_path / 'none.json')]) == 2


def test_spelled_out_time_is_a_documented_gap():
    assert tc.check_text('الساعة تلاتة') == []


import json as _json
import pytest as _pt


@_pt.mark.parametrize('card', [{}, {'schema': 1, 'hash': 'abc', 'size': 10}, {'kind': 'cover'}, {'title': '  '}])
def test_cli_card_without_body_text_exits_2(tmp_path, card, capsys):
    p = tmp_path / 'c.json'; p.write_text(_json.dumps(card))
    assert tc.main(['--card', str(p)]) == 2
    assert tc.check_card(card, {}) == []


def test_cli_card_json_flag_prints_json(tmp_path, capsys):
    p = tmp_path / 'c.json'; p.write_text(_json.dumps({'title': 'حكاية'}))
    assert tc.main(['--card', str(p), '--json']) == 0
    assert _json.loads(capsys.readouterr().out)['status'] == 'CLEAR'
    p.write_text(_json.dumps({'title': 'عرض ٥٠'}))
    assert tc.main(['--card', str(p), '--json']) == 1


def test_kind_is_meta_not_body():
    assert tc.check_card({'title': 'حكاية', 'kind': 'cover'}, {}) == []
    assert tc.check_card({'title': 5}, {})[0][0] == 'invalid'


def test_cta_phone_declared_matches_and_assets_meta():
    card = {'name': 'ا', 'cta': 'اطلبه واتساب ٢٠١٠٠٠٠٠٠٠٠٠', 'cta_phone': '٢٠١٠٠٠٠٠٠٠٠٠', 'assets': {'photo': {'sha256': 'x'}}}
    assert tc.check_card(card, {'cta_phone': '٢٠١٠٠٠٠٠٠٠٠٠'}) == []
    assert 'declared_mismatch' in [k for k, _ in tc.check_card(card, {'cta_phone': '٢٠١٠٠٠٠٠٠٠٠١'})]
    assert 'declared_unverified' in [k for k, _ in tc.check_card(card, {})]
    other = dict(card, cta='اطلبه واتساب ٠١٢٣٤٥٦٧٨٩١')
    assert 'digit' in [k for k, _ in tc.check_card(other, {'cta_phone': '٢٠١٠٠٠٠٠٠٠٠٠'})]


# --- ثقبي البوابة (مراجعة ريم 5 ديسمبر) ---
def test_allow_as_string_is_invalid_not_per_char():
    # قبل الإصلاح: allow='٥٠' كان بيتحول لحرفين مسموحين ويرجع فاضي
    r = tc.check_card({'title': 'عرض ٥٠٠'}, {'allow': '٥٠'})
    assert [k for k, _ in r] == ['invalid_expected']


def test_allow_list_with_non_string_is_invalid():
    r = tc.check_card({'title': 'حكاية'}, {'allow': ['٥٠', 5]})
    assert [k for k, _ in r] == ['invalid_expected']


def test_declared_field_missing_from_card_fails():
    # قبل الإصلاح: السكريبت بيعلن time_chip والكارت من غيره = فاضي (سكوت)
    r = tc.check_card({'title': 'حكاية'}, {'time_chip': '٣:١٠ ص'})
    assert [k for k, _ in r] == ['declared_missing']


def test_declared_field_present_and_matching_still_clean():
    assert tc.check_card({'title': 'حكاية', 'time_chip': '٣:١٠ ص'}, {'time_chip': '٣:١٠ ص'}) == []


def test_kind_text_is_checked_but_plain_token_passes():
    assert tc.check_card({'title': 'حكاية', 'kind': 'series'}, {}) == []
    r = tc.check_card({'title': 'حكاية', 'kind': 'عرض ٥٠٠'}, {})
    assert r and all(k == 'digit' for k, _ in r)
