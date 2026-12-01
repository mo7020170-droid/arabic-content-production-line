#!/usr/bin/env python3
"""Numeric lint for captions. Prints a pass/fail count per rule, then the flagged lines.
Rules mirror the manual QA checklist (docs/QA-CHECKLIST.md). It supports the human review, it does not replace it.
Usage:
  python3 caption_lint.py captions.txt                        # lint only
  python3 caption_lint.py captions.txt --write-baseline b.json # record today's numbers as the reference
  python3 caption_lint.py captions.txt --baseline b.json       # lint, and fail if any number got worse
A regression is a rule flagged more often than in the reference, or fewer clean captions.
Exit code: 1 when any caption is flagged or any regression is found, 0 only when every caption is clean.
Plain percentages (for example "70% of viewers") are NOT flagged: educational captions use them.
Discounts are flagged through the word "خصم". Review any percentage claim by hand.
"""
import json, re, sys

PRICE = re.compile(r'(جنيه|ج\.م|EGP|(?<![A-Za-z])LE(?![A-Za-z])|\$|USD|دولار|سعر|أسعار|اسعار|الأسعار|الاسعار|بس\s*\d|خصم)', re.I)
LATIN_DIGITS = re.compile(r'[0-9]')
PROMISE = re.compile(r'(مضمون|هتكسب|هتربح|أرباح|ربح مضمون|نتيجة مضمونة)')
RULES = ('price_or_discount', 'latin_digits', 'result_promise', 'too_many_hashtags')

def lint(line):
    problems = []
    if PRICE.search(line): problems.append('price_or_discount')
    if LATIN_DIGITS.search(line): problems.append('latin_digits')
    if PROMISE.search(line): problems.append('result_promise')
    if line.count('#') > 5: problems.append('too_many_hashtags')
    return problems

def measure(lines):
    """Return the numbers this run is judged by: caption count, clean count, per-rule counts."""
    rules = {r: 0 for r in RULES}
    flagged = []
    for number, line in enumerate(lines, 1):
        problems = lint(line)
        if not problems:
            continue
        flagged.append((number, problems, line))
        for p in problems:
            rules[p] += 1
    return {'captions': len(lines), 'clean': len(lines) - len(flagged), 'rules': rules}, flagged

def regressions(now, baseline):
    """Anything that got worse since the baseline: a rule flagged more often, or fewer clean captions."""
    out = []
    for rule in RULES:
        was = baseline.get('rules', {}).get(rule, 0)
        if now['rules'][rule] > was:
            out.append(f'{rule}: {was} -> {now["rules"][rule]}')
    was_clean = baseline.get('clean', 0)
    if now['clean'] < was_clean:
        out.append(f'clean_captions: {was_clean} -> {now["clean"]}')
    return out

def main(path, baseline=None, write_baseline=None):
    lines = [l.strip() for l in open(path, encoding='utf-8') if l.strip()]
    now, flagged = measure(lines)
    print(f'captions: {now["captions"]}')
    print(f'clean: {now["clean"]}')
    for r in RULES:
        print(f'{r}: {now["rules"][r]} flagged')
    if flagged:
        print('flagged lines:')
        for number, problems, line in flagged:
            snippet = line if len(line) <= 70 else line[:70] + '...'
            print(f'  line {number} [{" ".join(problems)}]: {snippet}')
    if write_baseline:
        with open(write_baseline, 'w', encoding='utf-8') as f:
            json.dump(now, f, ensure_ascii=False, indent=2)
        print(f'baseline written: {write_baseline}')
        return 0
    worse = []
    if baseline:
        worse = regressions(now, json.load(open(baseline, encoding='utf-8')))
        if worse:
            print('regressions:')
            for w in worse:
                print(f'  {w}')
        else:
            print('regressions: none')
    return 1 if worse or now['clean'] != now['captions'] else 0

def _arg(flag, argv):
    return argv[argv.index(flag) + 1] if flag in argv else None

if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1], baseline=_arg('--baseline', sys.argv),
                  write_baseline=_arg('--write-baseline', sys.argv)))
