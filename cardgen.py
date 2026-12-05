#!/usr/bin/env python3
# cardgen.py — مولّد كروت دعائية 1080x1350 من كتالوج المتجر (مسودات للمراجعة فقط)
# الاستخدام: python3 cardgen.py --name "اسم المنتج" --badge "الفئة" --hook "سطر الهوك" --out card.png --c1 "#1c1c1e" --c2 "#3a3a3c"
import argparse
import hashlib
import json
import os
from PIL import Image, ImageDraw, ImageFont, features
import fit_text
import text_check

# كل نص بيترسم لازم يعدّي من T() بحقل اسمه: مفيش dr.text خارجها (اختبار AST بيمسك ده).
# DRAWN = اللي اترسم فعلًا (حقل، سطر). card.json بيتكتب منه ومن نفس القيم دي.
DRAWN = []

def T(dr, xy, text, field, **kw):
    DRAWN.append((field, text))
    dr.text(xy, text, **kw)

import sys as _sys
CTA = os.environ.get('CTA_PHONE')
CTA_TEXT_OVERRIDE = os.environ.get('CTA_TEXT')
if not CTA and not CTA_TEXT_OVERRIDE:
    _sys.exit('CTA_PHONE environment variable is required (your WhatsApp order number, e.g. 01XXXXXXXXX)')
AR_DIGITS = str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩')
def ard(s): return s.translate(AR_DIGITS)
# CTA strip text: override with CTA_TEXT when the card is not a product order card
# (e.g. the template promo pack uses the app's own CTA).
CTA_TEXT = CTA_TEXT_OVERRIDE or ('\u0627\u0637\u0644\u0628\u0647 \u0648\u0627\u062a\u0633\u0627\u0628 '
    + CTA.translate(str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩')))
# A public card must never carry a phone number: digits in the CTA strip get scraped and reused.
# Order cards (the WhatsApp number is the whole point) pass --allow-digits; every other card type
# fails loudly here instead of shipping a number by accident.
assert features.check('raqm'), "PIL raqm required"

FONT_BOLD = "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf"

def hex2rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

def luma(rgb):
    r, g, b = rgb[:3]
    return 0.299 * r + 0.587 * g + 0.114 * b

def shade(rgb, k):
    return tuple(max(0, min(255, int(c * k))) for c in rgb[:3])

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

def brand_row(img, dr, W, SC, brand, logo_path, ink=(255, 255, 255)):
    """Logo (right) + app name (left of it) centred at the top, so a card read alone says what it is."""
    size = int(104 * SC)
    gap = int(22 * SC)
    f = ImageFont.truetype(FONT_BOLD, max(30, int(54 * SC)))
    text_w = dr.textlength(brand, font=f, direction='rtl', language='ar') if brand else 0
    total = (size if logo_path else 0) + (gap if (logo_path and brand) else 0) + text_w
    x0 = (W - total) / 2
    row_cy = int(150 * SC)
    logo_x = x0
    if logo_path:
        lg = Image.open(logo_path).convert('RGBA').resize((size, size), Image.LANCZOS)
        mask = Image.new('L', (size, size), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, size, size), fill=255)
        img.paste(lg, (int(x0), int(row_cy - size / 2)), mask)
        logo_x = x0 + size + gap
    if brand:
        T(dr, (logo_x + text_w, row_cy), brand, 'brand', font=f, fill=ink, anchor='rm',
                direction='rtl', language='ar')
    return int(96 * SC) + int(108 * SC)  # vertical space the brand row takes


SPEC_ALIASES = {'title': 'name', 'line2': 'hook'}
SPEC_KEYS = set(text_check.BODY_FIELDS) | {'time_chip', 'episode', 'kind', 'schema'}


def build_card(a):
    """card.json المقصود رسمه: المصدر الوحيد للنص. بيرجع (card, expected).
    ard() بيتطبّق هنا قبل الفحص، فالنص اللي بيتفحص ويتكتب هو اللي بيترسم فعلًا."""
    if a.card:
        if a.name or a.badge or a.hook or a.brand:
            _sys.exit('--card هو المصدر الوحيد للنص: متستخدمش --name/--badge/--hook/--brand معاه')
        try:
            with open(a.card, 'rb') as f:
                spec = json.loads(f.read().decode('utf-8'))
        except (OSError, ValueError) as ex:
            _sys.exit('card spec ما اتقراش: %s' % ex)
        if not isinstance(spec, dict):
            _sys.exit('card spec لازم يكون object')
        spec = {SPEC_ALIASES.get(k, k): v for k, v in spec.items()}
        extra = sorted(set(spec) - SPEC_KEYS)
        if extra:
            _sys.exit('حقول مش معروفة في card spec (ما بنرسمش من حقل مش مفحوص): %s' % extra)
    else:
        spec = {'name': a.name, 'badge': a.badge, 'hook': a.hook}
        if a.brand:
            spec['brand'] = a.brand
    for k in ('name', 'badge', 'hook'):
        if not isinstance(spec.get(k), str) or not spec[k].strip():
            _sys.exit('الحقل %s مطلوب (نص)' % k)
    card = {k: spec[k] for k in spec if k != 'schema'}
    for k in ('name', 'badge', 'hook'):
        card[k] = ard(card[k])
    card['cta'] = card.get('cta') or CTA_TEXT
    phone = ard(CTA) if CTA else ''
    expected = {}
    if a.expect:
        try:
            with open(a.expect, 'rb') as f:
                expected = json.loads(f.read().decode('utf-8'))
        except (OSError, ValueError) as ex:
            _sys.exit('expect ما اتقراش: %s' % ex)
    if phone and phone in card['cta']:
        card['cta_phone'] = phone          # رقم معلن: بيتقارن بالثابت (CTA_PHONE) حرف برقم
        expected['cta_phone'] = phone
    return card, expected


def asset_info(path, drawn):
    if not path:
        return None
    with open(path, 'rb') as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    return {'file': os.path.basename(path), 'sha256': sha, 'drawn': drawn, 'text_checked': False}


def write_card_json(a, card, expected, photo_drawn, W, H):
    """بعد الحفظ: بيطابق اللي اترسم فعلًا (DRAWN) بالحقول، ويكتب card.json جنب الـPNG."""
    by = {}
    for f, t in DRAWN:
        by.setdefault(f, []).append(t)
    for f in by:
        if f not in card:
            _sys.exit('اترسم نص بحقل مش في card: %s' % f)
    for f in list(text_check.BODY_FIELDS) + ['time_chip', 'episode']:
        want = card.get(f)
        if want and ' '.join(by.get(f, [])).split() != want.split():
            _sys.exit('النص المرسوم للحقل %s مش هو اللي في card (مرسوم: %r)' % (f, by.get(f)))
    texts = {f: card[f] for f in sorted(card) if f in text_check.BODY_FIELDS or f in ('time_chip', 'episode', 'cta_phone')}
    out = dict(card)
    out.update({'schema': 1, 'file': os.path.basename(a.out), 'size': '%dx%d' % (W, H),
                'text_sha256': hashlib.sha256(json.dumps(texts, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest(),
                'assets': {k: v for k, v in (('photo', asset_info(a.photo, photo_drawn)), ('logo', asset_info(a.logo, bool(a.logo)))) if v}})
    bad = text_check.check_card(out, expected)
    if bad:
        _sys.exit('text_check رفض card.json المكتوب: ' + '; '.join('%s=%r' % x for x in bad))
    jp = os.path.splitext(a.out)[0] + '.json'
    with open(jp, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write('\n')
    print('card.json', jp)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--card', default=None, help='card spec JSON: المصدر الوحيد للنص (title/line2 بيتحوّلوا لـname/hook). مينفعش مع --name/--badge/--hook/--brand')
    p.add_argument('--expect', default=None, help='JSON بقيم السكريبت المعلنة: {"time_chip": ..., "episode": ...}')
    p.add_argument('--name'); p.add_argument('--badge'); p.add_argument('--hook')
    p.add_argument('--out', required=True)
    p.add_argument('--size', default='1080x1350', help='WxH, e.g. 1080x1350 or 1080x1080')
    p.add_argument('--photo', default=None, help='optional product photo to embed')
    p.add_argument('--logo', default=None, help='optional brand logo (drawn as a circle at the top)')
    p.add_argument('--brand', default=None, help='optional app name next to the logo, e.g. منشوري')
    p.add_argument('--cta-pad', type=int, default=0, help='extra bottom padding so a story reply bar never covers the CTA')
    p.add_argument('--allow-digits', action='store_true', help='allow digits in the CTA (order cards only; never for promo cards)')
    p.add_argument('--no-center', action='store_true', help='keep text at the top instead of centring it in the free space')
    p.add_argument('--center-bias', type=float, default=0.25, help='0 = text right under the badge, 0.5 = centred in the free space')
    p.add_argument('--c1', default='#1c1c1e')
    p.add_argument('--c2', default='#3a3a3c')
    a = p.parse_args()
    if a.allow_digits:
        print('تنبيه: --allow-digits ما بقاش له أثر. الرقم بيتسمح بس لو هو رقم الواتساب المعلن (cta_phone).', file=_sys.stderr)
    card, expected = build_card(a)
    bad = text_check.check_card(card, expected)
    if bad:
        _sys.exit('text_check رفض الكارت قبل الرسم، ما اترسمش حاجة: ' + '; '.join('%s=%r' % x for x in bad))
    a.name, a.badge, a.hook, a.cta = card['name'], card['badge'], card['hook'], card['cta']
    a.brand = card.get('brand')
    DRAWN.clear()
    W, H = (int(x) for x in a.size.split('x'))
    SC = min(W / 1080.0, H / 1350.0)  # layout scale: bounded by BOTH axes so wide/narrow sizes stay in bounds
    cta_top = H - int(230 * SC) - max(0, a.cta_pad)

    # Light palettes (the gym set ends near-white) make white text and a white CTA pill disappear.
    # Flip to dark ink on light backgrounds so every card stays readable.
    c1_rgb, c2_rgb = hex2rgb(a.c1), hex2rgb(a.c2)
    light_bg = luma(c2_rgb) > 190
    ink = shade(c2_rgb, 0.28) if light_bg else (255, 255, 255)
    hook_ink = shade(c2_rgb, 0.40) if light_bg else (235, 235, 240)
    pill_fill = c1_rgb if light_bg else (255, 255, 255)
    pill_text = (255, 255, 255) if light_bg else c1_rgb

    img = gradient(W, H, a.c1, a.c2)
    dr = ImageDraw.Draw(img)

    badge_f = ImageFont.truetype(FONT_BOLD, max(24, int(40 * SC)))
    cta_f = ImageFont.truetype(FONT_BOLD, max(28, int(52 * SC)))

    # brand row (logo + app name) above the badge
    brand_h = 0
    if a.brand or a.logo:
        brand_h = brand_row(img, dr, W, SC, a.brand or '', a.logo, ink=ink)
        dr = ImageDraw.Draw(img)

    # badge pill (RGBA overlay so translucency works, white text on top)
    bw = dr.textlength(a.badge, font=badge_f, direction='rtl', language='ar')
    pill_w, pill_h = bw + int(80 * SC), int(84 * SC)
    px, py = (W - pill_w) / 2, int(120 * SC) + brand_h
    overlay = Image.new('RGBA', img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    if light_bg:
        od.rounded_rectangle([px, py, px + pill_w, py + pill_h], radius=int(42 * SC), fill=(255, 255, 255, 120), outline=ink, width=2)
    else:
        od.rounded_rectangle([px, py, px + pill_w, py + pill_h], radius=int(42 * SC), fill=(255, 255, 255, 46), outline=(255, 255, 255, 255), width=2)
    img = Image.alpha_composite(img.convert('RGBA'), overlay).convert('RGB')
    dr = ImageDraw.Draw(img)
    T(dr, (W / 2, py + pill_h / 2), a.badge, 'badge', font=badge_f, fill=ink, anchor='mm', direction='rtl', language='ar')

    # name + hook: measure the block and fit it between the badge and the CTA strip.
    # Lines are drawn from their top edge ('ma' anchor) with a fixed ascent+descent height,
    # so the measured block height is exactly what gets drawn.
    name_w, hook_w = W - int(160 * SC), W - int(200 * SC)
    top, between = int(430 * SC) + int(brand_h * 0.45), int(40 * SC)
    budget = cta_top - top
    scale, name_size, hook_size, fitted = fit_text.fit_scale(
        dr, a.name, a.hook, FONT_BOLD, FONT_REG,
        max(40, int(88 * SC)), max(24, int(48 * SC)), name_w, hook_w, 0.12, budget, between)
    name_f = ImageFont.truetype(FONT_BOLD, name_size)
    hook_f = ImageFont.truetype(FONT_REG, hook_size)
    print(f'fit: scale {scale:.2f} name {name_size} hook {hook_size} budget {budget}')
    if not fitted:
        print('WARNING: text does not fit even at the smallest size. Shorten the name or hook.', file=_sys.stderr)

    n_gap = max(2, int(name_size * 0.12))
    h_gap = max(2, int(hook_size * 0.12))
    name_lines = fit_text.wrap(dr, a.name, name_f, name_w)
    hook_lines = fit_text.wrap(dr, a.hook, hook_f, hook_w)
    block_h = (len(name_lines) * (fit_text.line_height(name_f) + n_gap) - n_gap + between
               + len(hook_lines) * (fit_text.line_height(hook_f) + h_gap) - h_gap)

    y = top
    if not a.no_center:
        free = cta_top - int(60 * SC) - top - block_h
        if free > 0:
            y += int(free * a.center_bias)  # tall sizes (story) get some air above, most of it below the block

    for ln in name_lines:
        T(dr, (W / 2, y), ln, 'name', font=name_f, fill=ink, anchor='ma', direction='rtl', language='ar')
        y += fit_text.line_height(name_f) + n_gap
    y += between - n_gap

    for ln in hook_lines:
        T(dr, (W / 2, y), ln, 'hook', font=hook_f, fill=hook_ink, anchor='ma', direction='rtl', language='ar')
        y += fit_text.line_height(hook_f) + h_gap

    photo_drawn = False
    # optional product photo (rounded box between hook and CTA)
    if a.photo:
        ph = Image.open(a.photo).convert('RGB')
        avail = cta_top - y - int(60 * SC)  # space left above the CTA strip
        if card.get('time_chip') or card.get('episode'):
            avail -= int(70 * SC)  # صف الحلقة/الساعة بياخد مكانه فوق البار، الصورة مبتركبش عليه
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
            photo_drawn = True
            dr = ImageDraw.Draw(img)
        else:
            print('warn: not enough room for the photo above the CTA strip; photo skipped')

    # time_chip / episode: بيترسموا بس لو الكارت معلنهم (قيمتهم اتقارنت بالسكريبت في text_check)
    tc, ep = card.get('time_chip'), card.get('episode')
    if tc or ep:
        # صف واحد متمركز: الحلقة يمين (أول قراية في RTL) · نقطة دهبي · الساعة شمال.
        # لونه أهدى من العنوان (كريمي ٧٥٪ فوق الخلفية) عشان شريط الـCTA يفضل أقوى حاجة تحت.
        chip_f = ImageFont.truetype(FONT_BOLD, max(24, int(36 * SC)))
        chip_ink = hook_ink if light_bg else tuple(int(0.75 * c + 0.25 * b) for c, b in zip((240, 230, 205), c2_rgb))
        gold = (201, 162, 39)
        parts = [(f, t) for f, t in (('episode', ep), ('time_chip', tc)) if t]
        kw = dict(font=chip_f, direction='rtl', language='ar')
        widths = [dr.textlength(t, **kw) for _, t in parts]
        dot_d, gap = max(6, int(10 * SC)), int(18 * SC)
        total = sum(widths) + ((2 * gap + dot_d) if len(parts) == 2 else 0)
        boxes = [dr.textbbox((0, 0), t, anchor='rm', **kw) for _, t in parts]
        bottom = max(bx[3] for bx in boxes)
        cy = cta_top - int(58 * SC) - bottom          # أسفل الحبر = ٥٨ بكسل (مقياس) فوق البار
        x = (W + total) / 2                           # الحافة اليمين للوحدة كلها
        for i, (f, t) in enumerate(parts):
            T(dr, (x, cy), t, f, fill=chip_ink, anchor='rm', **kw)
            x -= widths[i]
            if i == 0 and len(parts) == 2:
                x -= gap
                dr.ellipse([x - dot_d, cy - dot_d / 2, x, cy + dot_d / 2], fill=gold)   # شكل، مش نص
                x -= dot_d + gap
    # CTA strip
    dr.rounded_rectangle([int(120 * SC), cta_top, W - int(120 * SC), cta_top + int(120 * SC)], radius=int(40 * SC), fill=pill_fill)
    T(dr, (W / 2, cta_top + int(60 * SC)), a.cta, 'cta', font=cta_f, fill=pill_text, anchor='mm', direction='rtl', language='ar')

    img.save(a.out)
    try:
        write_card_json(a, card, expected, photo_drawn, W, H)
    except SystemExit:
        for f in (a.out, os.path.splitext(a.out)[0] + '.json'):
            if os.path.exists(f):
                os.remove(f)
        raise
    print("saved", a.out)

if __name__ == '__main__':
    main()
