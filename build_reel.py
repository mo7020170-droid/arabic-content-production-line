#!/usr/bin/env python3
# build_reel.py — يبني ريل 1080x1920 (9:16) من كروت PNG بحركة Ken Burns وموسيقى مولدة محليًا
# Usage: python3 build_reel.py OUT.mp4 CARD1.png CARD2.png [CARD3.png ...]
# Needs: Pillow + ffmpeg. كل الموسيقى بتتولد بـffmpeg (sine) — مفيش عينات خارجية.
import subprocess, sys
from PIL import Image

W, H, FPS, SEC_PER_CARD = 1080, 1920, 30, 3

def kb_frames(path, n):
    """Ken Burns: zoom بطيء من 1.0 لـ1.08 على ن فريم، يطلع rawvideo bytes."""
    img = Image.open(path).convert('RGB')
    iw, ih = img.size
    scale = max(W / iw, H / ih)
    img = img.resize((int(iw * scale * 1.1), int(ih * scale * 1.1)), Image.LANCZOS)
    out = []
    for i in range(n):
        t = i / max(n - 1, 1)
        z = 1.0 + 0.08 * t
        cw, ch = int(W * z), int(H * z)
        x = (img.size[0] - cw) // 2
        y = (img.size[1] - ch) // 2
        frame = img.crop((x, y, x + cw, y + ch)).resize((W, H), Image.LANCZOS)
        out.append(frame.tobytes())
    return out

def main():
    out, cards = sys.argv[1], sys.argv[2:]
    assert cards, "give at least one card png"
    n = FPS * SEC_PER_CARD
    total = n * len(cards)
    audio = ("sine=frequency=220:duration={d}[pad];sine=frequency=90:duration={d}[kick];"
             "sine=frequency=8000:duration={d}[hat];[pad][kick][hat]amix=inputs=3,"
             "loudnorm=I=-16:TP=-3,alimiter=limit=0.7079[a]").format(d=total / FPS)
    cmd = (['ffmpeg', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
            '-filter_complex', audio, '-map', '0:v', '-map', '[a]',
            '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', out])
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    for c in cards:
        for fb in kb_frames(c, n):
            proc.stdin.write(fb)          # streaming — ممنوع تجميع الفريمات في الرام (OOM)
    proc.stdin.close()
    rc = proc.wait()
    print('reel saved:', out, 'rc=', rc)

if __name__ == '__main__':
    main()
