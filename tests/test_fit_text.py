import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image, ImageDraw
import fit_text

FONT_B = "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf"

def _draw():
    img = Image.new('RGB', (1080, 1350))
    return ImageDraw.Draw(img)

def test_wrap_respects_width():
    dr = _draw()
    font = fit_text.ImageFont.truetype(FONT_R, 48)
    lines = fit_text.wrap(dr, "عينة مجانية من حزمة الهوكات الجاهزة للفيديوهات القصيرة على المتجر", font, 700)
    assert len(lines) >= 2
    assert all(dr.textlength(ln, font=font, direction='rtl', language='ar') <= 700 for ln in lines)

def test_long_text_gets_a_smaller_size_than_short_text():
    dr = _draw()
    short = fit_text.fit_scale(dr, "هوكات", "سطر قصير", FONT_B, FONT_R, 88, 48, 920, 880, 0.12, 300, 40)
    long = fit_text.fit_scale(dr, "حزمة الهوكات الجاهزة للفيديوهات القصيرة على المتجر الرقمي", "سطر طويل جدًا بيشرح كل حاجة عن الحزمة واللي جواها بالتفصيل", FONT_B, FONT_R, 88, 48, 920, 880, 0.12, 300, 40)
    assert long[1] < short[1]

def test_fitted_block_fits_the_budget():
    dr = _draw()
    name = "حزمة الهوكات الجاهزة للفيديوهات القصيرة على المتجر الرقمي"
    hook = "سطر طويل جدًا بيشرح كل حاجة عن الحزمة واللي جواها بالتفصيل الممل"
    scale, n_size, h_size, fitted = fit_text.fit_scale(dr, name, hook, FONT_B, FONT_R, 88, 48, 920, 880, 0.12, 690, 40)
    n_font = fit_text.ImageFont.truetype(FONT_B, n_size)
    h_font = fit_text.ImageFont.truetype(FONT_R, h_size)
    n_gap, h_gap = int(n_size * 0.12), int(h_size * 0.12)
    total = (fit_text.block_height(dr, fit_text.wrap(dr, name, n_font, 920), n_font, n_gap)
             + 40
             + fit_text.block_height(dr, fit_text.wrap(dr, hook, h_font, 880), h_font, h_gap))
    assert fitted and total <= 690

def test_impossible_text_reports_not_fitted():
    dr = _draw()
    huge = " ".join(["كلمة"] * 200)
    scale, n_size, h_size, fitted = fit_text.fit_scale(dr, huge, huge, FONT_B, FONT_R, 88, 48, 920, 880, 0.12, 300, 40)
    assert fitted is False

def test_line_height_is_fixed_per_font():
    font = fit_text.ImageFont.truetype(FONT_R, 48)
    ascent, descent = font.getmetrics()
    assert fit_text.line_height(font) == ascent + descent
