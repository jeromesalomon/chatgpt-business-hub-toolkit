#!/usr/bin/env python3
"""Summarize a Business Hub export (from scripts/bh-export.js) as Markdown.

Usage:
  python3 analysis/analyze.py business-hub-export-YYYY-MM-DD.json
  python3 analysis/analyze.py export.json --logs visits.csv     # compare clicks with log visits

visits.csv: two columns, date (YYYY-MM-DD, UTC day) and visits (count of visits from ChatGPT in your logs).
Standard library only.
"""
import argparse
import csv
import json
import math
import sys
from collections import Counter


def metric(day_metrics, name):
    for m in day_metrics or []:
        if m.get('metric') == name:
            return m
    return None


def pearson(xs, ys):
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if not sx or not sy:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def pct(a, b):
    return f'{100 * a / b:.1f}%' if b else 'n/a'


def summarize_profile(p, logs):
    out = []
    prof = p.get('profile') or {}
    ins = p.get('insights') or {}
    label = (ins.get('identity') or {}).get('reporting_website_label') or prof.get('display_name') or p.get('business_profile_id')
    out.append(f'## {label}')
    if p.get('error') or p.get('insights_error'):
        out.append(f"Export error: {json.dumps(p.get('error') or p.get('insights_error'))[:300]}")
        return out
    out.append(f"- Profile type: `{prof.get('profile_type')}`, scope `{ins.get('analytics_scope')}`, role `{prof.get('relationship')}`")
    md = ins.get('metadata') or {}
    out.append(f"- History available: {md.get('available_start_date')} to {md.get('available_end_date_exclusive')} (exclusive), "
               f"published {md.get('published_at')}, time basis `{md.get('time_basis')}`")

    days = ins.get('days') or {}
    dates = sorted(days)
    ments, clicks, both_m, both_c, unavailable = 0, 0, 0, 0, 0
    series = []
    for d in dates:
        m = metric(days[d], 'entity_shown')
        c = metric(days[d], 'website_click')
        mv = m.get('event_count') if m else None
        cv = c.get('event_count') if c else None
        if mv is None:
            unavailable += 1
        else:
            ments += mv
        if cv is not None:
            clicks += cv
        if mv is not None and cv is not None:
            both_m += mv
            both_c += cv
        series.append((d, mv, cv))
    out.append(f'- Days in export: {len(dates)} ({unavailable} without mention data, not zeros)')
    out.append(f'- Mentions: {ments:,}; website clicks: {clicks:,}; click rate on days with both: {pct(both_c, both_m)}')
    for n in (7, 28):
        tail = [s for s in series if s[1] is not None][-n:]
        if tail:
            m_ = sum(s[1] for s in tail)
            c_ = sum(s[2] or 0 for s in tail)
            out.append(f'- Last {n} days that have data, between {tail[0][0]} and {tail[-1][0]}: {m_:,} mentions, {c_:,} clicks ({pct(c_, m_)})')
    top = sorted([s for s in series if s[1] is not None], key=lambda s: -s[1])[:3]
    if top:
        out.append('- Busiest days: ' + ', '.join(f'{d} ({mv:,})' for d, mv, _ in top))
    if ments and ments < 15 * max(1, len(dates) // 28):
        out.append('- Low volume: the dashboard probably shows "—" for this profile while the API returns counts.')

    # topics
    td = (p.get('topics') or {}).get('days') or {}
    if td:
        tot = sum((t.get('total') or 0) for t in td.values())
        mat = sum((t.get('matched') or 0) for t in td.values())
        oth = sum((t.get('other') or 0) for t in td.values())
        unm = sum((t.get('unmatched') or 0) for t in td.values())
        clusters = Counter()
        labels = {}
        for t in td.values():
            for k in t.get('topics') or []:
                clusters[k['semantic_cluster_id']] += k.get('mention_count') or 0
                labels[k['semantic_cluster_id']] = k.get('semantic_cluster_label')
        out.append(f'- Topics, {len(td)} days: {tot:,} mentions, unmatched {pct(unm, tot)}, '
                   f'matched outside the daily top 5 {pct(oth, tot)}, distinct topics seen {len(clusters)}')
        for cid, n in clusters.most_common(8):
            out.append(f'  - `{cid}` {labels.get(cid)}: {n:,} ({pct(n, tot)})')

    # breakdowns
    for dim, chunks in (p.get('breakdowns') or {}).items():
        agg = Counter()
        for ch in chunks:
            for row in ch.get('breakdown') or []:
                m = metric(row.get('metrics'), 'entity_shown')
                if m and m.get('event_count') is not None:
                    agg[row.get('value')] += m['event_count']
        if agg:
            out.append(f'- Breakdown by {dim} (mentions): ' + ', '.join(f'{k}: {v:,}' for k, v in agg.most_common()))

    # website access
    wc = p.get('website_crawl') or {}
    if 'status' in wc:
        out.append(f"- Website access: `{wc.get('status')}`, reason `{wc.get('reason')}`, last crawled {wc.get('last_crawled_at')}")

    # agent
    ag = p.get('agent') or {}
    if ag.get('config'):
        i = ag.get('insights_28d') or {}
        out.append(f"- Agent: `{ag['config'].get('status')}`; last 28 days: {i.get('observed_conversations')} conversations, "
                   f"{i.get('multi_turn_conversations')} multi-turn, {i.get('product_clicks')} product clicks; facts through {i.get('facts_through')}")
    elif ag.get('note'):
        out.append(f"- Agent: not available (`{ag.get('note')}`)")

    # logs
    if logs:
        xs, ys, hub, vis = [], [], 0, 0
        for d, _, cv in series:
            if cv is not None and d in logs:
                xs.append(cv)
                ys.append(logs[d])
                hub += cv
                vis += logs[d]
        r = pearson(xs, ys)
        out.append(f"- Logs check, {len(xs)} shared days: {hub:,} Hub clicks vs {vis:,} log visits ({pct(vis, hub)} found), "
                   f"daily correlation {r:.2f}" if r is not None else f'- Logs check: {len(xs)} shared days, not enough to compare')
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('export')
    ap.add_argument('--logs', help='CSV with date,visits (UTC days)')
    a = ap.parse_args()
    data = json.load(open(a.export, encoding='utf-8'))
    logs = {}
    if a.logs:
        with open(a.logs, newline='', encoding='utf-8') as f:
            for row in csv.DictReader(f):
                logs[row['date']] = int(float(row['visits']))
    lines = [f"# Business Hub export summary ({data.get('exported_at', '?')[:10]})", '']
    for p in data.get('profiles', []):
        lines += summarize_profile(p, logs) + ['']
    lines.append('Reminder: mentions are appearances in answers (citations included), not people; clicks are recorded clicks, not visits; days are ingestion days in UTC.')
    sys.stdout.write('\n'.join(lines) + '\n')


if __name__ == '__main__':
    main()
