#!/usr/bin/env python3
"""Numeric lint for captions. Prints a pass/fail count per rule, then the flagged lines.
Rules mirror the manual QA checklist (docs/QA-CHECKLIST.md). It supports the human review, it does not replace it.
Usage: python3 caption_lint.py captions.txt   (one caption per line)
"""
import re, sys

PRICE = re.compile(r'(جنيه|ج\.م|EGP|LE\b|\$|USD|دولار|سعر|بس\s*\d|خصم|%|٪)', re.I)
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

def main(path):
    lines = [l.strip() for l in open(path, encoding='utf-8') if l.strip()]
    rules = {}
    flagged = []
    for number, line in enumerate(lines, 1):
        problems = lint(line)
        if not problems:
            continue
        flagged.append((number, problems, line))
        for p in problems:
            rules[p] = rules.get(p, 0) + 1
    print(f'captions: {len(lines)}')
    for r in RULES:
        print(f'{r}: {rules.get(r, 0)} flagged')
    if flagged:
        print('flagged lines:')
        for number, problems, line in flagged:
            snippet = line if len(line) <= 70 else line[:70] + '...'
            print(f'  line {number} [{" ".join(problems)}]: {snippet}')
    return 1 if rules else 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
