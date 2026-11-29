# Visual identity spec

## Sizes
| Output | Size | Notes |
|---|---|---|
| Pinterest pin | 1000x1500 | |
| Social card | 1080x1350 | cardgen.py |
| Reel | 1080x1920 (9:16), 15s | Ken Burns template |

## Typography
- Headlines: NotoSansArabic-Bold (no Latin glyphs, no "+", no "|").
- Arabic text with Pillow raqm, direction='rtl'.
- Unified Arabic-Indic digits in each output.
- Big legible reel text; CTA above y=1550.

## Colors
- One fixed gradient per product category (top to bottom), white text.
- Translucent category badge pill on top, solid CTA strip at the bottom.

## Audio
- Locally synthesized (ffmpeg sine pad + 90 Hz kick + hat). No external samples.
- loudnorm I=-16 TP=-3, alimiter 0.7079.
