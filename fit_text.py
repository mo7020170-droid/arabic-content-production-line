#!/usr/bin/env python3
"""Fit an Arabic text block into a fixed box by measuring it, instead of guessing font sizes.

Pillow measures text with draw.textlength (width) and draw.textbbox (line box). With libraqm
(direction='rtl', language='ar') the same calls work for Arabic. This module wraps the text at a
given width, measures the wrapped block, and picks the largest scale where the block still fits
the height budget, so a long product name can never run into the CTA strip.
"""
from PIL import ImageFont

RTL = {'direction': 'rtl', 'language': 'ar'}

def wrap(draw, text, font, max_w):
    words, lines, cur = text.split(), [], ''
    for w in words:
        trial = (cur + ' ' + w).strip()
        if draw.textlength(trial, font=font, **RTL) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines

def line_height(font):
    """Fixed line height for the font (ascent + descent), so every line takes the same room."""
    ascent, descent = font.getmetrics()
    return ascent + descent

def block_height(draw, lines, font, gap):
    if not lines:
        return 0
    return line_height(font) * len(lines) + gap * (len(lines) - 1)

def fits(draw, text, font, max_w, budget, gap):
    """True when every word fits the width and the wrapped block fits the height budget."""
    if any(draw.textlength(w, font=font, **RTL) > max_w for w in text.split()):
        return False
    return block_height(draw, wrap(draw, text, font, max_w), font, gap) <= budget

def fit_scale(draw, name, hook, name_path, hook_path, name_max, hook_max,
              name_w, hook_w, gap_ratio, budget, between, low=0.25, high=1.0, steps=30):
    """Largest common scale for the name and hook sizes where name + between + hook fits the budget.

    `between` is the fixed space in pixels between the name block and the hook block.
    Returns (scale, name_size, hook_size, fitted). Sizes keep their ratio, so the design stays consistent.
    `fitted` is False when even the smallest scale does not fit: the caller must warn, never stay silent.
    """
    best = (low, max(10, int(name_max * low)), max(10, int(hook_max * low)), False)

    def ok(scale):
        n_size, h_size = max(10, int(name_max * scale)), max(10, int(hook_max * scale))
        n_font, h_font = ImageFont.truetype(name_path, n_size), ImageFont.truetype(hook_path, h_size)
        n_gap, h_gap = max(2, int(n_size * gap_ratio)), max(2, int(h_size * gap_ratio))
        if not fits(draw, name, n_font, name_w, budget, n_gap):
            return None
        n_h = block_height(draw, wrap(draw, name, n_font, name_w), n_font, n_gap)
        left = budget - n_h - between
        if not fits(draw, hook, h_font, hook_w, left, h_gap):
            return None
        return (scale, n_size, h_size, True)

    lo, hi = low, high
    for _ in range(steps):
        mid = (lo + hi) / 2
        got = ok(mid)
        if got:
            best = got
            lo = mid
        else:
            hi = mid
    return best
