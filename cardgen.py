#!/usr/bin/env python3
# cardgen.py — مولّد كروت دعائية 1080x1350 من كتالوج المتجر (مسودات للمراجعة فقط)
# الاستخدام: python3 cardgen.py --name "اسم المنتج" --badge "الفئة" --hook "سطر الهوك" --out card.png --c1 "#1c1c1e" --c2 "#3a3a3c"
import argparse
import os
from PIL import Image, ImageDraw, ImageFont, features

import sys as _sys
CTA = os.environ.get('CTA_PHONE')
if not CTA:
    _sys.exit('CTA_PHONE environment variable is required (your WhatsApp order number, e.g. 01XXXXXXXXX)')
AR_DIGITS = str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩')
def ard(s): return s.translate(AR_DIGITS)
CTA_TEXT = '\u0627\u0637\u0644\u0628\u0647 \u0648\u0627\u062a\u0633\u0627\u0628 ' + CTA.translate(str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩'))
assert features.check('raqm'), "PIL raqm required"

W, H = 1080, 1350
FONT_BOLD = "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf"

def hex2rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

def gradient(w, h, c1, c2):
    top, bot = hex2rgb(c1), hex2rgb(c2)
    img = Image.new('RGB', (w, h))
    dr = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        dr.line([(0, y), (w, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)))
    return img

def wrap_rtl(draw, text, font, max_w):
    words, lines, cur = text.split(), [], ""
    for w_ in words:
        trial = (cur + " " + w_).strip()
        if draw.textlength(trial, font=font, direction='rtl', language='ar') <= max_w:
            cur = trial
        else:
            if cur: lines.append(cur)
            cur = w_
    if cur: lines.append(cur)
    return lines

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--name', required=True)
    p.add_argument('--badge', required=True)
    p.add_argument('--hook', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--c1', default='#1c1c1e')
    p.add_argument('--c2', default='#3a3a3c')
    a = p.parse_args()

    img = gradient(W, H, a.c1, a.c2)
    dr = ImageDraw.Draw(img)

    badge_f = ImageFont.truetype(FONT_BOLD, 40)
    name_f = ImageFont.truetype(FONT_BOLD, 88)
    hook_f = ImageFont.truetype(FONT_REG, 48)
    cta_f = ImageFont.truetype(FONT_BOLD, 52)

    # badge pill (RGBA overlay so translucency works, white text on top)
    a.badge, a.name, a.hook = ard(a.badge), ard(a.name), ard(a.hook)
    bw = dr.textlength(a.badge, font=badge_f, direction='rtl', language='ar')
    pill_w, pill_h = bw + 80, 84
    px, py = (W - pill_w) / 2, 120
    overlay = Image.new('RGBA', img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.rounded_rectangle([px, py, px + pill_w, py + pill_h], radius=42, fill=(255, 255, 255, 46), outline=(255, 255, 255, 255), width=2)
    img = Image.alpha_composite(img.convert('RGBA'), overlay).convert('RGB')
    dr = ImageDraw.Draw(img)
    dr.text((W / 2, py + pill_h / 2), a.badge, font=badge_f, fill='white', anchor='mm', direction='rtl', language='ar')

    # product name (wrapped, centered)
    lines = wrap_rtl(dr, a.name, name_f, W - 160)
    y = 430
    for ln in lines:
        dr.text((W / 2, y), ln, font=name_f, fill='white', anchor='mm', direction='rtl', language='ar')
        y += 120

    # hook
    hook_lines = wrap_rtl(dr, a.hook, hook_f, W - 200)
    y += 40
    for ln in hook_lines:
        dr.text((W / 2, y), ln, font=hook_f, fill=(235, 235, 240), anchor='mm', direction='rtl', language='ar')
        y += 72

    # CTA strip
    dr.rounded_rectangle([120, H - 230, W - 120, H - 110], radius=40, fill='white')
    c1 = hex2rgb(a.c1)
    dr.text((W / 2, H - 170), CTA_TEXT, font=cta_f, fill=c1, anchor='mm', direction='rtl', language='ar')

    img.save(a.out)
    print("saved", a.out)

if __name__ == '__main__':
    main()
