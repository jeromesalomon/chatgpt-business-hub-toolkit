#!/usr/bin/env python3
"""Add a bh-export.js file to your archive (hub.csv and topics.csv). Python 3.9+, no dependency.

  python3 scripts/import_export.py business-hub-export-2026-12-28.json [--profile example.com] [--dir .]

Existing rows are never changed: each export adds rows with its own snapshot_date.
"""
import argparse, csv, json, sys
from pathlib import Path

HUB = ['snapshot_date', 'date_utc', 'mentions', 'clicks', 'definition']
TOPICS = ['snapshot_date', 'date_utc', 'topic', 'mentions']


def add(path, fields, rows):
    old = list(csv.DictReader(path.open(newline='', encoding='utf-8-sig'))) if path.exists() else []
    keys = [f for f in fields if f in ('snapshot_date', 'date_utc', 'topic')]
    seen = {tuple(r[k] for k in keys) for r in old}
    new = [r for r in rows if tuple(r[k] for k in keys) not in seen]
    with path.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fields, restval='', extrasaction='ignore')
        w.writeheader()
        w.writerows(old + new)
    print(f'{path}: {len(new)} rows added, {len(old)} kept')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('export')
    ap.add_argument('--profile', help='website of the profile, if the export has several')
    ap.add_argument('--dir', default='.')
    a = ap.parse_args()
    d = json.load(open(a.export, encoding='utf-8'))
    snap = d['exported_at'][:10]
    name = lambda p: ((p.get('insights') or {}).get('identity') or {}).get('reporting_website_label') or (p.get('profile') or {}).get('display_name') or 'unknown'
    profiles = [p for p in d['profiles'] if p.get('insights') and (not a.profile or name(p) == a.profile)]
    if len(profiles) != 1:
        sys.exit('Choose one profile with --profile: ' + ', '.join(name(p) for p in d['profiles'] if p.get('insights')))
    p = profiles[0]
    version = p['insights'].get('metadata', {}).get('metric_definition_version', '')
    hub, topics = [], []
    for day, metrics in sorted(p['insights']['days'].items()):
        v = {m['metric']: m.get('event_count') for m in metrics}
        # A missing day stays empty: it is not a zero
        hub.append({'snapshot_date': snap, 'date_utc': day, 'mentions': '' if v.get('entity_shown') is None else v['entity_shown'],
                    'clicks': '' if v.get('website_click') is None else v['website_click'], 'definition': version})
    for day, t in sorted(((p.get('topics') or {}).get('days') or {}).items()):
        rows = [(x['semantic_cluster_label'], x['mention_count']) for x in t.get('topics', [])]
        rows += [('Other topics', t.get('other')), ('No topic', t.get('unmatched'))]
        topics += [{'snapshot_date': snap, 'date_utc': day, 'topic': k, 'mentions': n} for k, n in rows if n is not None]
    out = Path(a.dir)
    out.mkdir(parents=True, exist_ok=True)
    add(out / 'hub.csv', HUB, hub)
    add(out / 'topics.csv', TOPICS, topics)
    print(f'{name(p)}, definition {version or "unknown"}')


if __name__ == '__main__':
    main()
