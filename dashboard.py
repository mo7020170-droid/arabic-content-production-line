#!/usr/bin/env python3
"""لوحة تحكم ثابتة (بند ٥، v0): بتقرا ledger.jsonl وerrors.jsonl وتكتب ملف HTML واحد بيتفتح من الجهاز.

مفيش سيرفر ولا قاعدة بيانات ولا شبكة (الصفحة مفيهاش أي مورد خارجي). كل رقم ظاهر مصدره السجل:
اللي مالوش مصدر مبيظهرش. كل نص من السجل بيتعمله escape. اللوحة قراءة بس، مبتكتبش في السجلات.

  python3 dashboard.py [--ledger ledger.jsonl] [--errors errors.jsonl] [--out dashboard.html] [--today YYYY-MM-DD]
"""
import argparse
import hashlib
import html
import os
import sys
from datetime import datetime

import errors as errmod
import ledger as ledmod

HERE = os.path.dirname(os.path.abspath(__file__))
OPEN = ledmod.OPEN_STATES
AR_STATE = {'Pending': 'مستني', 'Assigned': 'متسلّمة', 'In Progress': 'شغّالة', 'Under Review': 'مستنية اعتماد',
            'Approved': 'معتمدة', 'Rejected': 'مرفوضة', 'Failed': 'فشلت', 'Completed': 'خلصت'}
AR_ERR = {'open': 'مفتوح', 'recovered': 'اتصلّح (من غير سبب مثبت)', 'resolved': 'مقفول بسبب'}


def e(x):
    return html.escape('' if x is None else str(x), quote=True)


def _sha(path):
    if not os.path.isfile(path):
        return None
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def _lines(path):
    if not os.path.isfile(path):
        return None
    with open(path, 'rb') as f:
        return sum(1 for l in f if l.strip())


def _due(t, today):
    d = (t.get('due') or '').strip()
    if not d:
        return None, ''
    try:
        dd = datetime.strptime(d[:10], '%Y-%m-%d').date()
    except ValueError:
        return 'bad', d
    return ('late' if dd < today and t['state'] in OPEN else 'ok'), d


def collect(ledger_path, errors_path, today):
    """-> dict بالبيانات بس (من غير HTML). أخطاء القراءة بترجع في notes مش بتختفي."""
    notes = []
    try:
        tasks = ledmod.tasks(ledmod._read(ledger_path))
    except (ValueError, KeyError, OSError) as ex:
        tasks = {}
        notes.append('السجل ما اتقراش: %s' % ex)
    errs = {}
    orphans = []
    if _lines(errors_path) is None:
        notes.append('ملف الأخطاء مش موجود (لسه ما اتسجلش خطأ، أو المسار غلط): ' + os.path.basename(errors_path))
    else:
        errmod.ERRORS_FILE = errors_path
        try:
            errs = errmod.errors()
            orphans = list(errmod.ORPHANS)
        except SystemExit as ex:
            notes.append('سجل الأخطاء متكسّر وما اتقراش: %s' % ex)
    return {'tasks': tasks, 'errors': errs, 'orphans': orphans, 'notes': notes, 'today': today,
            'src': {'ledger': (os.path.basename(ledger_path), _lines(ledger_path), _sha(ledger_path)),
                    'errors': (os.path.basename(errors_path), _lines(errors_path), _sha(errors_path))}}


def render(d):
    tasks, errs, today = d['tasks'], d['errors'], d['today']
    out = ['<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width,initial-scale=1"><title>لوحة التحكم</title>',
           '<style>body{font-family:system-ui,"Noto Sans Arabic",sans-serif;margin:1rem;max-width:60rem}'
           'table{border-collapse:collapse;width:100%;margin:.5rem 0 1.5rem}td,th{border:1px solid #bbb;padding:.35rem .5rem;text-align:right;vertical-align:top}'
           '.late{background:#fde2e2}.warn{background:#fff3cd;padding:.5rem}.mono{font-family:monospace;direction:ltr;unicode-bidi:embed;font-size:.8rem}'
           '</style></head><body>',
           '<h1>لوحة التحكم (قراءة بس)</h1>',
           '<p>اتولّدت: %s. كل رقم هنا مصدره السجل، واللي مالوش مصدر مش ظاهر.</p>' % e(today)]
    for n in d['notes']:
        out.append('<p class="warn">%s</p>' % e(n))
    # ١) المهام
    out.append('<h2>١) المهام حسب الحالة</h2>')
    if not tasks:
        out.append('<p>مفيش مهام في السجل.</p>')
    else:
        counts = {}
        for t in tasks.values():
            counts[t['state']] = counts.get(t['state'], 0) + 1
        out.append('<p>' + ' · '.join('%s: %d' % (e(AR_STATE.get(s, s)), c) for s, c in sorted(counts.items())) + '</p>')
        out.append('<table><tr><th>الرقم</th><th>العنوان</th><th>الحالة</th><th>صاحبها</th><th>الموعد</th><th>الأولوية</th></tr>')
        for t in sorted(tasks.values(), key=lambda t: t['id']):
            flag, due = _due(t, today)
            cls = ' class="late"' if flag == 'late' else ''
            dtxt = e(due) + (' (متأخرة)' if flag == 'late' else ' (تاريخ مش مفهوم)' if flag == 'bad' else '')
            out.append('<tr%s><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
                cls, e(t['id']), e(t.get('title')), e(AR_STATE.get(t['state'], t['state'])), e(t.get('owner')), dtxt or '—', e(t.get('priority'))))
        out.append('</table>')
    # ٢) الاعتمادات
    out.append('<h2>٢) الاعتمادات</h2>')
    appr = [(t, ev) for t in tasks.values() for ev in t['history'] if ev['event'] == 'approved']
    if not appr:
        out.append('<p>مفيش اعتمادات في السجل.</p>')
    else:
        out.append('<table><tr><th>المهمة</th><th>اللي اعتمد</th><th>وقت الحدث</th><th>اتكتب بواسطة</th><th>اتسجّل بأثر رجعي؟</th><th>ملاحظة</th></tr>')
        for t, ev in sorted(appr, key=lambda x: x[1]['ts']):
            out.append('<tr><td>%s %s</td><td>%s (%s)</td><td class="mono">%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
                e(t['id']), e(t.get('title')), e(ev.get('by')), e(ev.get('role')), e(ev['ts']), e(ev.get('recorded_by') or 'غير مسجّل'),
                ('أيوه' if ev.get('backfilled') else 'لأ') if ev.get('written_at') else 'غير معروف (السطر قديم من غير written_at)', e(ev.get('note'))))
        out.append('</table>')
    files = [(t, f) for t in tasks.values() for f in t.get('files', [])]
    if files:
        out.append('<h3>الملفات المرفقة (بصمة كاملة)</h3><table><tr><th>المهمة</th><th>الملف</th><th>sha256</th></tr>')
        for t, f in files:
            out.append('<tr><td>%s</td><td class="mono">%s</td><td class="mono">%s</td></tr>' % (e(t['id']), e(os.path.basename(f['path'])), e(f['sha256'])))
        out.append('</table>')
    # ٣) الأخطاء
    out.append('<h2>٣) الأخطاء</h2>')
    if not errs and not d['orphans']:
        out.append('<p>مفيش أخطاء مسجّلة.</p>')
    else:
        opn = [x for x in errs.values() if x['status'] == 'open']
        out.append('<p>مفتوحة: %d من %d.</p>' % (len(opn), len(errs)))
        out.append('<table><tr><th>الرقم</th><th>فين</th><th>الحالة</th><th>المحاولات</th><th>آخر نتيجة</th><th>السبب</th></tr>')
        for eid, x in sorted(errs.items()):
            last = x['attempts'][-1]
            out.append('<tr><td>%s</td><td>%s</td><td>%s</td><td>%d</td><td>%s</td><td>%s</td></tr>' % (
                e(eid), e(x.get('where')), e(AR_ERR.get(x['status'], x['status'])), len(x['attempts']), e(last.get('result')), e(x.get('cause') or '—')))
        out.append('</table>')
        if d['orphans']:
            out.append('<p class="warn">أحداث بلا سجل أصلي (retry/resolve لرقم مالوش log): %d: %s</p>' % (
                len(d['orphans']), e(', '.join(o['id'] for o in d['orphans']))))
    # المصدر
    out.append('<h2>المصدر</h2><table><tr><th>الملف</th><th>الأسطر</th><th>sha256</th></tr>')
    for k in ('ledger', 'errors'):
        name, n, sha = d['src'][k]
        out.append('<tr><td>%s</td><td>%s</td><td class="mono">%s</td></tr>' % (e(name), n if n is not None else 'مش موجود', e(sha or '—')))
    out.append('</table></body></html>')
    return '\n'.join(out)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--ledger', default=ledmod.LEDGER_FILE)
    ap.add_argument('--errors', default=errmod.ERRORS_FILE)
    ap.add_argument('--out', default=os.path.join(HERE, 'dashboard.html'))
    ap.add_argument('--today')
    a = ap.parse_args(argv)
    today = datetime.strptime(a.today, '%Y-%m-%d').date() if a.today else datetime.now().date()
    d = collect(a.ledger, a.errors, today)
    page = render(d)
    tmp = a.out + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(page)
    os.replace(tmp, a.out)
    print('كتبت %s (%d مهمة، %d خطأ)' % (a.out, len(d['tasks']), len(d['errors'])))
    return 0


if __name__ == '__main__':
    sys.exit(main())
