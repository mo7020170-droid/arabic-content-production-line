#!/usr/bin/env python3
"""Remove the background of a product photo and save a transparent PNG (free, runs locally).
Uses rembg (MIT). First run downloads a ~176 MB model. Usage: python3 remove_bg.py in.jpg out.png
The result still needs a visual check: edges around hair, glass and shadows can be rough."""
import sys
from PIL import Image
try:
    from rembg import remove
except ImportError:
    sys.exit('rembg is not installed. Run: pip install rembg')

def main(src, dst):
    out = remove(Image.open(src).convert('RGB'))
    out.save(dst)
    print(f'saved {dst} ({out.mode}, corner alpha {out.getpixel((0, 0))[3]})')

if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
