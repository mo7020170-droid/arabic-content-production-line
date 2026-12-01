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
