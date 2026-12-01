#!/usr/bin/env python3
"""Check that a font really has a glyph for every character in a text, before rendering.

Arabic text drawn with NotoSansArabic and a Latin letter (or any missing character) comes out as
tofu boxes. This reads the font's cmap with fontTools and lists the characters the font cannot draw.
Usage: python3 font_coverage.py "نص للفحص" [--font PATH] [--font PATH ...]
"""
import argparse, sys
from fontTools.ttLib import TTFont

DEFAULT_FONTS = [
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
]

def covered(font_path, text):
    """Return the characters of text that the font has no glyph for (whitespace ignored)."""
    font = TTFont(font_path, fontNumber=0, lazy=True)
    cmap = set()
    for table in font['cmap'].tables:
        cmap.update(table.cmap.keys())
    font.close()
    return sorted({ch for ch in text if not ch.isspace() and ord(ch) not in cmap})

def main():
    p = argparse.ArgumentParser()
    p.add_argument('text')
    p.add_argument('--font', action='append', default=None)
    a = p.parse_args()
    fonts = a.font or DEFAULT_FONTS
    bad = 0
    for path in fonts:
        missing = covered(path, a.text)
        name = path.rsplit('/', 1)[-1]
        if missing:
            bad = 1
            shown = ' '.join(f'{ch!r}(U+{ord(ch):04X})' for ch in missing)
            print(f'FAIL {name}: missing {shown}')
        else:
            print(f'PASS {name}: every character has a glyph')
    return bad

if __name__ == '__main__':
    sys.exit(main())
