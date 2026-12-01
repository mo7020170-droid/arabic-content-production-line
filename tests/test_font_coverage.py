import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import font_coverage

BOLD = "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf"

def test_arabic_text_is_covered():
    assert font_coverage.covered(BOLD, "حزمة الهوكات ١٢٣") == []

def test_latin_letters_are_reported_missing():
    missing = font_coverage.covered(BOLD, "واتساب 01XXXXXXXXX")
    assert 'X' in missing

def test_spaces_are_ignored():
    assert ' ' not in font_coverage.covered(BOLD, "نص فيه مسافات")
