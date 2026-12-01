import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from caption_lint import lint

def test_clean_caption_passes():
    assert lint('عينة مجانية من حزمة الهوكات. #فيديو') == []

def test_price_flagged():
    assert 'price_or_discount' in lint('الكتاب بـ ١٠٠ جنيه')

def test_latin_digits_flagged():
    assert 'latin_digits' in lint('٢٠ صفحة و 5 ألوان')

def test_promise_flagged():
    assert 'result_promise' in lint('ربح مضمون من أول أسبوع')

def test_hashtag_limit():
    assert 'too_many_hashtags' in lint('#a #b #c #d #e #f')

def test_main_reports_line_numbers(tmp_path, capsys):
    import caption_lint
    path = tmp_path / 'captions.txt'
    path.write_text('عينة مجانية من حزمة الهوكات. #فيديو\nالكتاب بـ ١٠٠ جنيه\n', encoding='utf-8')
    code = caption_lint.main(str(path))
    out = capsys.readouterr().out
    assert code == 1
    assert 'line 2 [price_or_discount]' in out
    assert 'line 1' not in out

def test_main_clean_file_returns_zero(tmp_path, capsys):
    import caption_lint
    path = tmp_path / 'captions.txt'
    path.write_text('عينة مجانية من حزمة الهوكات. #فيديو\n', encoding='utf-8')
    code = caption_lint.main(str(path))
    out = capsys.readouterr().out
    assert code == 0
    assert 'flagged lines' not in out

def test_baseline_written_then_unchanged_is_not_a_regression(tmp_path, capsys):
    import caption_lint
    caps = tmp_path / 'captions.txt'
    caps.write_text('الكتاب بـ ١٠٠ جنيه\nعينة مجانية. #فيديو\n', encoding='utf-8')
    base = tmp_path / 'base.json'
    assert caption_lint.main(str(caps), write_baseline=str(base)) == 0
    capsys.readouterr()
    code = caption_lint.main(str(caps), baseline=str(base))
    assert code == 1  # a flagged caption still fails the lint
    assert 'regressions: none' in capsys.readouterr().out

def test_worse_numbers_are_a_regression(tmp_path, capsys):
    import caption_lint
    base = tmp_path / 'base.json'
    base.write_text('{"captions": 2, "clean": 2, "rules": {"price_or_discount": 0, "latin_digits": 0, "result_promise": 0, "too_many_hashtags": 0}}', encoding='utf-8')
    caps = tmp_path / 'captions.txt'
    caps.write_text('عينة مجانية. #فيديو\nالكتاب بـ ١٠٠ جنيه\n', encoding='utf-8')
    assert caption_lint.main(str(caps), baseline=str(base)) == 1
    out = capsys.readouterr().out
    assert 'price_or_discount: 0 -> 1' in out
    assert 'clean_captions: 2 -> 1' in out

def test_better_numbers_are_not_a_regression(tmp_path, capsys):
    import caption_lint
    base = tmp_path / 'base.json'
    base.write_text('{"captions": 2, "clean": 1, "rules": {"price_or_discount": 1, "latin_digits": 0, "result_promise": 0, "too_many_hashtags": 0}}', encoding='utf-8')
    caps = tmp_path / 'captions.txt'
    caps.write_text('عينة مجانية. #فيديو\nنص تاني نضيف\n', encoding='utf-8')
    assert caption_lint.main(str(caps), baseline=str(base)) == 0
    assert 'regressions: none' in capsys.readouterr().out

def test_le_inside_a_word_is_not_a_price():
    assert lint('Example and Google tips for beginners') == []

def test_le_as_a_currency_is_a_price():
    assert 'price_or_discount' in lint('الكتاب بـ 100 LE')

def test_arabic_prices_word_is_flagged():
    assert 'price_or_discount' in lint('شوف الأسعار في الرابط')

def test_plain_percentage_is_not_a_price_but_discount_is():
    assert 'price_or_discount' not in lint('٧٠٪ من المشاهدين بيكملوا الفيديو')
    assert 'price_or_discount' in lint('خصم ٢٠٪ النهارده')
