# Add a new product type (template) in 5 steps

A "kind" is a product type (coloring, prompts, course). Each kind needs a palette, a caption and a classifier rule. All of it lives in `build_catalog_pack.py`.

1. **Classifier.** In `classify(name)`, add a keyword rule that returns your new kind, for example `if 'قوالب' in name: return 'templates'`. Put it before the default `course` return.
2. **Palette, badge and card line.** Add the same key to three dicts: `PALETTES` (`'templates': ('#start', '#end')`), `BADGES` (the badge text on the card) and `HOOKS` (the one-line benefit on the card). A missing key crashes the build with a KeyError. White text sits on both colors, and the CTA text uses the first color on a white pill.
3. **Caption.** Add an `elif kind == 'templates':` branch in `caption_for()` with a hook and a body. Keep prices out. Keep the CTA at the end of the body.
4. **Contrast check.** Run `python contrast_check.py`. Every ratio must be at least 4.5. If one fails, darken that color and run it again.
5. **Test and look.** Add a case to `tests/test_catalog.py`, run `python -m pytest -q`, build a pack from `sample_catalog.csv`, and open the cards. Look at each card before using it.

Rules that still apply: no unverified claims or result promises in captions, Arabic digits everywhere, and a placeholder phone like `01XXXXXXXXX` in anything you commit.

- `python remove_bg.py in.jpg out.png` removes a photo background locally with rembg (free). Check the edges by eye.
