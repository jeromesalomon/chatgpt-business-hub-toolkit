#!/usr/bin/env python3
"""Draw Business Hub data as one HTML page. Python 3.9+, no dependency, nothing sent anywhere.

  python3 hub_charts.py --hub hub.csv [--topics topics.csv] [--changes changes.csv] [--pages daily.csv] [--out charts.html]
"""
import argparse, csv, html
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

W, LEFT, RIGHT, H = 900, 60, 30, 110


def read(path):
    with open(path, newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def num(v):
    return None if v is None or not str(v).strip() else float(str(v).replace(',', ''))


def latest(rows, key, value):
    """Last known value of each day (and topic). A blank in a new export doesn't erase an older figure."""
    out = {}
    for r in sorted(rows, key=lambda r: r['snapshot_date']):
        v = num(r.get(value))
        if v is not None or key(r) not in out:
            out[key(r)] = v
    return out


def fmt(v):
    return '-' if v is None else f'{v:,.0f}'


def chart(title, series, days, marks=(), sub=''):
    """series: [(name, {day: value})], one or two lines. Missing days leave a gap."""
    vals = [v for _, s in series for d, v in s.items() if v is not None and d in days]
    if not vals:
        return ''
    top = max(max(vals), 1)
    x = lambda d: LEFT + (d - days[0]).days / max((days[-1] - days[0]).days, 1) * (W - LEFT - RIGHT)
    y = lambda v: 14 + (1 - v / top) * (H - 14)
    b = [f'<line class="grid" x1="{LEFT}" x2="{W - RIGHT}" y1="14" y2="14"/><line class="base" x1="{LEFT}" x2="{W - RIGHT}" y1="{H}" y2="{H}"/>',
         f'<text x="{LEFT - 8}" y="18" text-anchor="end">{fmt(top)}</text><text x="{LEFT - 8}" y="{H + 4}" text-anchor="end">0</text>']
    step = max(7, (len(days) // 6 + 6) // 7 * 7)
    b += [f'<text x="{x(d):.1f}" y="{H + 20}" text-anchor="middle">{d:%b} {d.day}</text>' for d in days[::step]]
    for d, label in marks:
        if days[0] <= d <= days[-1]:
            b.append(f'<line class="mark" x1="{x(d):.1f}" x2="{x(d):.1f}" y1="14" y2="{H}"><title>{html.escape(label)}</title></line>')
    for i, (_, s) in enumerate(series):
        run = []
        for d in days + [None]:
            v = s.get(d) if d else None
            if v is not None:
                run.append((x(d), y(v)))
            elif run:
                pts = ' '.join(f'{a:.1f},{c:.1f}' for a, c in run)
                b.append(f'<polyline class="s{i}" points="{pts}"/>' if len(run) > 1 else f'<circle class="d{i}" cx="{run[0][0]:.1f}" cy="{run[0][1]:.1f}" r="3"/>')
                run = []
    w = (W - LEFT - RIGHT) / max(len(days) - 1, 1)
    for d in days:
        tip = f'{d:%a %b} {d.day}: ' + ', '.join(f'{n} {fmt(s.get(d))}' if len(series) > 1 else fmt(s.get(d)) for n, s in series)
        b.append(f'<rect class="hit" x="{x(d) - w / 2:.1f}" y="0" width="{w:.1f}" height="{H}"><title>{html.escape(tip)}</title></rect>')
    key = ''.join(f'<span class="k{i}">{html.escape(n)}</span>' for i, (n, _) in enumerate(series)) if len(series) > 1 else ''
    return f'<figure><figcaption><b>{html.escape(title)}</b> {html.escape(sub)} {key}</figcaption><svg viewBox="0 0 {W} {H + 26}" role="img" aria-label="{html.escape(title)}">{"".join(b)}</svg></figure>'


def table(head, rows):
    return '<div class="scroll"><table><tr>' + ''.join(f'<th>{html.escape(h)}</th>' for h in head) + '</tr>' + ''.join('<tr>' + ''.join(f'<td>{html.escape(str(c))}</td>' for c in r) + '</tr>' for r in rows) + '</table></div>'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--hub', required=True)
    ap.add_argument('--topics')
    ap.add_argument('--changes')
    ap.add_argument('--pages', help='daily.csv written by hub_logs.py, for the visits')
    ap.add_argument('--top', type=int, default=8, help='number of topics (default 8)')
    ap.add_argument('--out', default='charts.html')
    a = ap.parse_args()

    day = lambda r: date.fromisoformat(r['date_utc'])
    hub = read(a.hub)
    if not hub:
        raise SystemExit('No row in ' + a.hub)
    mentions, clicks = latest(hub, day, 'mentions'), latest(hub, day, 'clicks')
    days = [min(mentions) + timedelta(i) for i in range((max(mentions) - min(mentions)).days + 1)]
    marks = [(day(r), f"{r['date_utc']} {r['path']}: {r['change']}") for r in read(a.changes)] if a.changes else []
    out = ['<h1>Business Hub, day by day</h1><p>UTC days, latest figures. Gaps are missing days, not zeros. Dashed lines are your changes. Hover a day to read it.</p>',
           chart('Mentions', [('Mentions', mentions)], days, marks), chart('Clicks', [('Clicks', clicks)], days, marks)]

    if a.pages:
        visits = {date.fromisoformat(r['date_utc']): num(r['visits']) for r in read(a.pages)}
        out.append(chart('Visits from ChatGPT', [('Visits', visits)], days, marks, 'from your logs'))

    weeks = defaultdict(lambda: [0, 0, 0])
    for d in days:
        if mentions.get(d) is not None and clicks.get(d) is not None:
            w = weeks[d - timedelta(d.weekday())]
            w[0] += mentions[d]; w[1] += clicks[d]; w[2] += 1
    out.append('<h2>Per week</h2>' + table(['Week of', 'Days', 'Mentions', 'Clicks', 'Click rate'], [[w, v[2], fmt(v[0]), fmt(v[1]), f'{v[1] / v[0]:.1%}' if v[0] else '-'] for w, v in sorted(weeks.items())]))

    if a.topics:
        rows = latest(read(a.topics), lambda r: (day(r), r['topic']), 'mentions')
        by, covered = defaultdict(dict), sorted({d for d, _ in rows})
        for (d, t), v in rows.items():
            by[t][d] = v
        rest = [t for t in ('Other topics', 'No topic') if t in by]
        names = sorted((t for t in by if t not in rest), key=lambda t: -sum(v or 0 for v in by[t].values()))[:a.top]
        full = [m for m in sorted({d - timedelta(d.weekday()) for d in covered}) if all(m + timedelta(i) in covered for i in range(7))]
        week = lambda t, m: sum(by[t].get(m + timedelta(i)) or 0 for i in range(7))
        tdays = [d for d in days if covered[0] <= d <= covered[-1]]
        out.append('<h2>Topics</h2><p>Each topic has its own scale. A topic outside the top five of a day is counted in "Other topics" that day, so small topics come and go. Here, a gap means that the topic was not in the top five that day, or that the day is missing.</p>')
        for t in names + rest:
            sub = ''
            if len(full) > 1:
                f, l = week(t, full[0]), week(t, full[-1])
                sub = f'{fmt(f)} in the first full week, {fmt(l)} in the last' + (f' ({(l - f) / f:+.0%})' if f >= 20 else '')
            out.append(chart(t, [(t, by[t])], tdays, marks, sub))

    snaps = defaultdict(dict)
    for r in hub:
        snaps[day(r)][r['snapshot_date']] = num(r['mentions'])
    first, last = {}, {}
    for d, s in snaps.items():
        v = [s[k] for k in sorted(s) if s[k] is not None]
        if len(v) > 1:
            first[d], last[d] = v[0], v[-1]
    if first and any(first[d] != last[d] for d in first):
        A, B = sum(first.values()), sum(last.values())
        out.append('<h2>Same days, two exports</h2><p>If all the days moved, the definition of the metric probably changed. Older days that are only in the first export are not comparable with the rest.</p>')
        out.append(chart('Mentions', [('First export', first), ('Last export', last)], sorted(first), (), f'{fmt(A)} then {fmt(B)}' + (f' ({(B - A) / A:+.1%})' if A else '')))

    css = ''':root{--ink:#16181b;--grey:#61666e;--line:#dcdfe2;--soft:#8a9099;--bg:#fff}@media(prefers-color-scheme:dark){:root{--ink:#f1f2f4;--grey:#a7adb5;--line:#3a3e44;--soft:#8a9099;--bg:#16181b}}
body{font:16px/1.5 system-ui,sans-serif;max-width:960px;margin:40px auto;padding:0 20px;color:var(--ink);background:var(--bg)}p,figcaption{color:var(--grey);font-size:14px}figcaption b{color:var(--ink);font-size:16px;margin-right:8px}figure{margin:26px 0}svg{width:100%;height:auto;display:block}svg text{font:12px ui-monospace,monospace;fill:var(--grey)}
.grid,.base{stroke:var(--line)}.mark{stroke:var(--ink);stroke-dasharray:3 4}polyline{fill:none;stroke-width:2;stroke-linejoin:round}.s0,.s1{stroke:var(--ink)}.d0,.d1{fill:var(--ink)}.s0:has(~.s1){stroke:var(--soft);stroke-dasharray:6 4}.hit{fill:transparent}.hit:hover{fill:var(--grey);fill-opacity:.15}
.k0,.k1{margin-left:14px}.k0:before,.k1:before{content:"";display:inline-block;width:18px;margin-right:6px;vertical-align:middle;border-top:2px dashed var(--soft)}.k1:before{border-top:2px solid var(--ink)}.scroll{overflow-x:auto}table{border-collapse:collapse;font-size:14px}td,th{text-align:left;padding:6px 18px 6px 0;border-bottom:1px solid var(--line)}'''
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Business Hub, day by day</title><style>{css}</style>{"".join(out)}</html>', encoding='utf-8')
    print(f'{a.out}: {len(days)} days, {sum(mentions.get(d) is None for d in days)} without mentions')


if __name__ == '__main__':
    main()
