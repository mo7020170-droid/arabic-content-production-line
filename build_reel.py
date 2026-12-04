#!/usr/bin/env python3
# build_reel.py — يبني ريل 1080x1920 (9:16) من كروت PNG بحركة Ken Burns وموسيقى مولدة محليًا
# Usage: python3 build_reel.py OUT.mp4 CARD1.png CARD2.png [CARD3.png ...] [--target-mb N]
#        python3 build_reel.py OUT.mp4 --reencode IN.mp4 [--target-mb N]
# Needs: Pillow + ffmpeg. كل الموسيقى بتتولد بـffmpeg (sine) — مفيش عينات خارجية.
#
# --target-mb: يخلي حجم الملف النهائي تحت السقف المطلوب، لأن استوديو يوتيوب بيرفض
# الملفات الكبيرة برسالة «تعذّر العثور على الملف أو قراءته» (٣ ميجا بتنجح، ٧ ميجا لأ).
# الرقم بيتحول لمعدل بت للفيديو من مدة الملف، والصوت ثابت ٩٦ كيلو.
import argparse
import json
import os
import subprocess
import sys
from PIL import Image

W, H, FPS, SEC_PER_CARD = 1080, 1920, 30, 3
AUDIO_KBPS = 96
SAFETY = 0.92      # هامش أمان: الـx264 بيعلى شوية عن الرقم المطلوب
MIN_VIDEO_KBPS = 60   # أقل معدل بيشتغل بيه x264 من غير ما الصورة تتفكك


def video_bitrate_for(target_mb, duration_s, audio_kbps=AUDIO_KBPS, safety=SAFETY):
    """معدل بت الفيديو (كيلو/ث) اللي يخلي الملف كله تحت target_mb.

    بيرجع (bitrate_kbps, ok). ok=False لما السقف ضيق أكتر من الحد الأدنى المعقول.
    """
    if duration_s <= 0:
        raise ValueError('duration must be positive')
    total_kbps = (target_mb * 1024 * 1024 * 8 / 1000.0) / duration_s
    video = (total_kbps - audio_kbps) * safety
    if video < MIN_VIDEO_KBPS:
        return MIN_VIDEO_KBPS, False
    return int(video), True


def duration_of(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                          '-of', 'json', path], capture_output=True, text=True, check=True)
    return float(json.loads(out.stdout)['format']['duration'])


def rate_flags(kbps):
    # maxrate = b:v نفسه، والـhrd cbr: التجربة وضّحت إن x264 بيتعدى الرقم المطلوب
    # بحوالي ٤٠٪ لو maxrate سايب — والنتيجة ملف أكبر من السقف اللي وعدنا بيه.
    return ['-b:v', f'{kbps}k', '-maxrate', f'{int(kbps)}k', '-bufsize', f'{int(kbps * 2)}k',
            '-x264-params', 'nal-hrd=cbr:force-cfr=1']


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


def build(out, cards, target_mb=None):
    n = FPS * SEC_PER_CARD
    total = n * len(cards)
    dur = total / FPS
    rate = []
    if target_mb:
        kbps, ok = video_bitrate_for(target_mb, dur)
        if not ok:
            print(f'warning: {target_mb}MB is tight for {dur:.1f}s — using the floor of {MIN_VIDEO_KBPS}k',
                  file=sys.stderr)
        rate = rate_flags(kbps)
    audio = ("sine=frequency=220:duration={d}[pad];sine=frequency=90:duration={d}[kick];"
             "sine=frequency=8000:duration={d}[hat];[pad][kick][hat]amix=inputs=3,"
             "loudnorm=I=-16:TP=-3,alimiter=limit=0.7079[a]").format(d=dur)
    cmd = (['ffmpeg', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
            '-filter_complex', audio, '-map', '0:v', '-map', '[a]',
            '-c:v', 'libx264', '-pix_fmt', 'yuv420p'] + rate +
           ['-c:a', 'aac', '-b:a', f'{AUDIO_KBPS}k', '-movflags', '+faststart', '-shortest', out])
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    for c in cards:
        for fb in kb_frames(c, n):
            proc.stdin.write(fb)          # streaming — ممنوع تجميع الفريمات في الرام (OOM)
    proc.stdin.close()
    rc = proc.wait()
    return rc


def reencode(out, src, target_mb, max_height=None):
    """يعيد ترميز فيديو موجود بنفس المقاس والـfps، بحجم تحت السقف.

    max_height: يصغّر الطول (مع الحفاظ على النسبة) — 720p بمعدل بت معقول بيبان أنضف
    من 1080p بمعدل بت ضعيف لما السقف ضيق.
    """
    dur = duration_of(src)
    kbps, ok = video_bitrate_for(target_mb, dur)
    if not ok:
        print(f'warning: {target_mb}MB is tight for {dur:.1f}s — using the floor of {MIN_VIDEO_KBPS}k',
              file=sys.stderr)
    vf = []
    if max_height:
        vf = ['-vf', f'scale=-2:{int(max_height)}:flags=lanczos']
    cmd = (['ffmpeg', '-y', '-i', src] + vf +
           ['-c:v', 'libx264', '-preset', 'medium', '-pix_fmt', 'yuv420p']
           + rate_flags(kbps) +
           ['-c:a', 'aac', '-b:a', f'{AUDIO_KBPS}k', '-movflags', '+faststart', out])
    rc = subprocess.run(cmd, stderr=subprocess.DEVNULL).returncode
    if rc != 0:
        return rc
    # تحقق فعلي: لو الملف طلع فوق السقف، جرّب مرة واحدة بمعدل أقل بنسبة الفرق.
    got = os.path.getsize(out) / (1024 * 1024)
    if got > target_mb * 1.02:
        scaled = max(MIN_VIDEO_KBPS, int(kbps * (target_mb / got) * 0.95))
        print(f'adjusting: {got:.2f}MB > {target_mb}MB, retrying at {scaled}k', file=sys.stderr)
        cmd2 = (['ffmpeg', '-y', '-i', src] + vf +
                ['-c:v', 'libx264', '-preset', 'medium', '-pix_fmt', 'yuv420p']
                + rate_flags(scaled) +
                ['-c:a', 'aac', '-b:a', f'{AUDIO_KBPS}k', '-movflags', '+faststart', out])
        rc = subprocess.run(cmd2, stderr=subprocess.DEVNULL).returncode
    return rc


def main():
    p = argparse.ArgumentParser(description='Build a 9:16 reel from cards, or shrink an existing video.')
    p.add_argument('out', help='output mp4')
    p.add_argument('cards', nargs='*', help='card png files (build mode)')
    p.add_argument('--target-mb', type=float, default=None, help='keep the file under this size in MB')
    p.add_argument('--reencode', default=None, help='re-encode this existing video instead of building from cards')
    p.add_argument('--max-height', type=int, default=None,
                   help='with --reencode: scale down to this height (e.g. 1280 for 720p)')
    a = p.parse_args()

    if a.reencode:
        if not a.target_mb:
            sys.exit('--reencode needs --target-mb (the whole point is landing under the upload cap)')
        rc = reencode(a.out, a.reencode, a.target_mb, a.max_height)
        print('reel saved:', a.out, 'rc=', rc)
        return

    assert a.cards, 'give at least one card png'
    rc = build(a.out, a.cards, a.target_mb)
    print('reel saved:', a.out, 'rc=', rc)


if __name__ == '__main__':
    main()
