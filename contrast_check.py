#!/usr/bin/env python3
# contrast_check.py: WCAG contrast check for card palettes.
# Text on cards is white (or near white) over a gradient from c1 to c2,
# and the CTA text is c1 on white. Both must pass the threshold.
# Usage: python3 contrast_check.py [--min 4.5]
import argparse, ast, re, sys

def _lin(v):
    v /= 255
    return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

def luminance(hexcolor):
    h = hexcolor.lstrip('#')
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)

def ratio(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)

def load_palettes(path='build_catalog_pack.py'):
    src = open(path, encoding='utf-8').read()
    m = re.search(r'PALETTES\s*=\s*(\{.*?\n\})', src, re.S)
    return ast.literal_eval(m.group(1)) if m else {}

def check(palettes, minimum=4.5):
    rows = []
    for name, (c1, c2) in palettes.items():
        text_c1 = ratio('#ffffff', c1)   # white text on gradient start
        text_c2 = ratio('#ffffff', c2)   # white text on gradient end
        cta = ratio(c1, '#ffffff')       # CTA text (c1) on white pill
        worst = min(text_c1, text_c2, cta)
        rows.append((name, text_c1, text_c2, cta, worst >= minimum))
    return rows

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--min', type=float, default=4.5)
    a = p.parse_args()
    ok = True
    for name, t1, t2, cta, passed in check(load_palettes(), a.min):
        print(f"{'PASS' if passed else 'FAIL'}  {name:10s} text/c1 {t1:.2f}  text/c2 {t2:.2f}  cta {cta:.2f}")
        ok &= passed
    sys.exit(0 if ok else 1)

if __name__ == '__main__':
    main()
