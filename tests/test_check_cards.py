import os
import subprocess
import sys

import check_cards

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def make_card(outdir, size='1080x1350', cta_pad='0', c1='#e65032', c2='#462800'):
    os.makedirs(outdir, exist_ok=True)
    env = dict(os.environ, CTA_TEXT='عايزنا نعملها لك')
    subprocess.run([sys.executable, os.path.join(HERE, 'cardgen.py'),
                    '--name', 'عروض نهاية الأسبوع', '--badge', 'عروض وخصومات',
                    '--hook', 'على منتجات مختارة', '--out', os.path.join(outdir, 'card.png'),
                    '--c1', c1, '--c2', c2, '--size', size, '--cta-pad', cta_pad],
                   check=True, env=env, capture_output=True)
    with open(os.path.join(outdir, 'caption.txt'), 'w', encoding='utf-8') as f:
        f.write('عروض نهاية الأسبوع — بسرعة.\n#منشوري #قوالب_سوشيال #تصميم_بوستات\n')
    with open(os.path.join(outdir, 'pack.md'), 'w', encoding='utf-8') as f:
        f.write('# pack\n')


def test_good_card_passes(tmp_path):
    d = str(tmp_path / 'post')
    make_card(d)
    assert check_cards.check_card(os.path.join(d, 'card.png'), (1080, 1350)) == []


def test_light_palette_card_passes(tmp_path):
    d = str(tmp_path / 'light')
    make_card(d, c1='#a6e04a', c2='#f2ffe8')
    assert check_cards.check_card(os.path.join(d, 'card.png'), (1080, 1350)) == []


def test_wrong_size_is_flagged(tmp_path):
    d = str(tmp_path / 'story')
    make_card(d, size='1080x1920', cta_pad='220')
    problems = check_cards.check_card(os.path.join(d, 'card.png'), (1080, 1350))
    assert any('المقاس' in p for p in problems)


def test_story_needs_bottom_margin(tmp_path):
    d = str(tmp_path / 'story2')
    make_card(d, size='1080x1920', cta_pad='0')
    problems = check_cards.check_card(os.path.join(d, 'card.png'), (1080, 1920), min_cta_bottom=200)
    assert any('لازق في الحافة' in p for p in problems)


def test_missing_caption_is_flagged(tmp_path):
    d = str(tmp_path / 'nocap')
    make_card(d)
    os.remove(os.path.join(d, 'caption.txt'))
    problems = check_cards.check_card(os.path.join(d, 'card.png'), (1080, 1350))
    assert any('caption.txt' in p for p in problems)


def test_price_in_caption_is_flagged(tmp_path):
    d = str(tmp_path / 'price')
    make_card(d)
    with open(os.path.join(d, 'caption.txt'), 'w', encoding='utf-8') as f:
        f.write('خصم ٣٠٪ على كل حاجة\n')
    problems = check_cards.check_card(os.path.join(d, 'card.png'), (1080, 1350))
    assert any('كابشن فيه مشكلة' in p for p in problems)
