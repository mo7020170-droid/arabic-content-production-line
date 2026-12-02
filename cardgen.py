#!/usr/bin/env python3
# cardgen.py — مولّد كروت دعائية 1080x1350 من كتالوج المتجر (مسودات للمراجعة فقط)
# الاستخدام: python3 cardgen.py --name "اسم المنتج" --badge "الفئة" --hook "سطر الهوك" --out card.png --c1 "#1c1c1e" --c2 "#3a3a3c"
import argparse
import os
from PIL import Image, ImageDraw, ImageFont, features
import fit_text

import sys as _sys
CTA = os.environ.get('CTA_PHONE')
if not CTA:
    _sys.exit('CTA_PHONE environment variable is required (your WhatsApp order number, e.g. 01XXXXXXXXX)')
AR_DIGITS = str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩')
def ard(s): return s.translate(AR_DIGITS)
# CTA strip text: override with CTA_TEXT when the card is not a product order card
# (e.g. the template promo pack uses the app's own CTA).
CTA_TEXT = os.environ.get('CTA_TEXT') or ('\u0627\u0637\u0644\u0628\u0647 \u0648\u0627\u062a\u0633\u0627\u0628 '
    + CTA.translate(str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩')))
assert features.check('raqm'), "PIL raqm required"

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
    return fit_text.wrap(draw, text, font, max_w)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--name', required=True)
    p.add_argument('--badge', required=True)
    p.add_argument('--hook', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--size', default='1080x1350', help='WxH, e.g. 1080x1350 or 1080x1080')
    p.add_argument('--photo', default=None, help='optional product photo to embed')
    p.add_argument('--c1', default='#1c1c1e')
    p.add_argument('--c2', default='#3a3a3c')
    a = p.parse_args()
    W, H = (int(x) for x in a.size.split('x'))
    SC = min(W / 1080.0, H / 1350.0)  # layout scale: bounded by BOTH axes so wide/narrow sizes stay in bounds

    img = gradient(W, H, a.c1, a.c2)
    dr = ImageDraw.Draw(img)

    badge_f = ImageFont.truetype(FONT_BOLD, max(24, int(40 * SC)))
    cta_f = ImageFont.truetype(FONT_BOLD, max(28, int(52 * SC)))

    # badge pill (RGBA overlay so translucency works, white text on top)
    a.badge, a.name, a.hook = ard(a.badge), ard(a.name), ard(a.hook)
    bw = dr.textlength(a.badge, font=badge_f, direction='rtl', language='ar')
    pill_w, pill_h = bw + int(80 * SC), int(84 * SC)
    px, py = (W - pill_w) / 2, int(120 * SC)
    overlay = Image.new('RGBA', img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.rounded_rectangle([px, py, px + pill_w, py + pill_h], radius=int(42 * SC), fill=(255, 255, 255, 46), outline=(255, 255, 255, 255), width=2)
    img = Image.alpha_composite(img.convert('RGBA'), overlay).convert('RGB')
    dr = ImageDraw.Draw(img)
    dr.text((W / 2, py + pill_h / 2), a.badge, font=badge_f, fill='white', anchor='mm', direction='rtl', language='ar')

    # name + hook: measure the block and fit it between the badge and the CTA strip.
    # Lines are drawn from their top edge ('ma' anchor) with a fixed ascent+descent height,
    # so the measured block height is exactly what gets drawn.
    name_w, hook_w = W - int(160 * SC), W - int(200 * SC)
    top, between = int(430 * SC), int(40 * SC)
    budget = (H - int(230 * SC)) - top
    scale, name_size, hook_size, fitted = fit_text.fit_scale(
        dr, a.name, a.hook, FONT_BOLD, FONT_REG,
        max(40, int(88 * SC)), max(24, int(48 * SC)), name_w, hook_w, 0.12, budget, between)
    name_f = ImageFont.truetype(FONT_BOLD, name_size)
    hook_f = ImageFont.truetype(FONT_REG, hook_size)
    print(f'fit: scale {scale:.2f} name {name_size} hook {hook_size} budget {budget}')
    if not fitted:
        print('WARNING: text does not fit even at the smallest size. Shorten the name or hook.', file=_sys.stderr)

    y = top
    n_gap = max(2, int(name_size * 0.12))
    for ln in fit_text.wrap(dr, a.name, name_f, name_w):
        dr.text((W / 2, y), ln, font=name_f, fill='white', anchor='ma', direction='rtl', language='ar')
        y += fit_text.line_height(name_f) + n_gap
    y += between - n_gap

    h_gap = max(2, int(hook_size * 0.12))
    for ln in fit_text.wrap(dr, a.hook, hook_f, hook_w):
        dr.text((W / 2, y), ln, font=hook_f, fill=(235, 235, 240), anchor='ma', direction='rtl', language='ar')
        y += fit_text.line_height(hook_f) + h_gap

    # optional product photo (rounded box between hook and CTA)
    if a.photo:
        ph = Image.open(a.photo).convert('RGB')
        cta_top = H - int(230 * SC)
        avail = cta_top - y - int(60 * SC)  # space left above the CTA strip
        box_w = min(int(760 * SC), W - int(240 * SC))
        box_h = min(int(420 * SC), avail)
        if box_h >= int(180 * SC):
            ph.thumbnail((box_w - 20, box_h - 20), Image.LANCZOS)
            overlay = Image.new('RGBA', img.size, (0, 0, 0, 0))
            od = ImageDraw.Draw(overlay)
            bx, by = (W - box_w) // 2, y + int(20 * SC)
            od.rounded_rectangle([bx, by, bx + box_w, by + box_h], radius=int(30 * SC), fill=(255, 255, 255, 255))
            img = Image.alpha_composite(img.convert('RGBA'), overlay).convert('RGB')
            img.paste(ph, (bx + (box_w - ph.size[0]) // 2, by + (box_h - ph.size[1]) // 2))
            dr = ImageDraw.Draw(img)
        else:
            print('warn: not enough room for the photo above the CTA strip; photo skipped')

    # CTA strip
    dr.rounded_rectangle([int(120 * SC), H - int(230 * SC), W - int(120 * SC), H - int(110 * SC)], radius=int(40 * SC), fill='white')
    c1 = hex2rgb(a.c1)
    dr.text((W / 2, H - int(170 * SC)), CTA_TEXT, font=cta_f, fill=c1, anchor='mm', direction='rtl', language='ar')

    img.save(a.out)
    print("saved", a.out)

if __name__ == '__main__':
    main()
