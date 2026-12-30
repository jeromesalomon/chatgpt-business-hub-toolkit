#!/usr/bin/env python3
"""Writes a synthetic log, Hub archive and change list. Every number is made up."""
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
random.seed(7)
here = Path(__file__).parent
start = datetime(2026, 10, 5, tzinfo=timezone.utc)
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/143.0 Safari/537.36'
SB = 'Mozilla/5.0 (compatible; OAI-SearchBot/1.3; +https://openai.com/searchbot)'
CU = 'Mozilla/5.0 (compatible; ChatGPT-User/1.0; +https://openai.com/bot)'
pages = ['/', '/guides/a', '/guides/b', '/guides/c', '/city/one', '/city/two']
log, hub = [], []
def add(t, url, ref, ua, ip):
    log.append((t, f'{ip} - - [{t:%d/%b/%Y:%H:%M:%S} +0000] "GET {url} HTTP/2.0" 200 5120 "{ref}" "{ua}"'))
for d in range(56):
    day = start + timedelta(days=d)
    at = lambda: day + timedelta(seconds=random.randrange(86400))
    arrivals = random.randint(4, 12)
    for _ in range(arrivals):
        p = random.choice(pages[1:])
        if random.random() < .15: add(at(), p, 'https://chatgpt.com/', UA, f'203.0.113.{random.randint(1, 250)}')
        else: add(at(), p + '?utm_source=chatgpt.com', '-', UA, f'203.0.113.{random.randint(1, 250)}')
    for p in pages:
        if random.random() < .8: add(at(), p, '-', SB, '198.51.100.5')
        if random.random() < .2: add(at(), p, '-', CU, '198.51.100.6')
    m = random.randint(80, 160)
    k = arrivals + random.randint(-1, 1)
    if d in range(20, 35): hub.append(f'2026-11-10,{day:%Y-%m-%d},{m},{k},nonlocal_reference_source_day_v2')
    if d >= 20: hub.append(f'2026-11-30,{day:%Y-%m-%d},{"" if d == 40 else round(m * 1.08)},{k},nonlocal_reply_source_day_v3')
# One monitoring tool on /city/two, every 3 hours, for the agent to spot
for i in range(9): add(datetime(2026, 11, 28, 1, tzinfo=timezone.utc) + timedelta(hours=3 * i), '/city/two?utm_source=chatgpt.com', '-', UA, '192.0.2.77')
(here / 'logs' / 'access.log').write_text('\n'.join(l for _, l in sorted(log)) + '\n')
(here / 'hub.csv').write_text('snapshot_date,date_utc,mentions,clicks,definition\n' + '\n'.join(sorted(hub)) + '\n')
(here / 'changes.csv').write_text('date_utc,path,change\n2026-11-20,/city/one,New listings\n')
# Topics: the split of each day's mentions (own random stream, so the files above don't change)
rnd, last = random.Random(3), {}
for r in hub:
    snap, day, m, *_ = r.split(',')
    if snap == '2026-11-30' and m: last[day] = int(m)
rows = []
for n, (day, m) in enumerate(sorted(last.items())):
    share = {'City guides and local tips': .30 + .006 * n, 'Travel planning and itineraries': .30 - .006 * n, 'Event tickets and prices': .12}
    left = m
    for t, s in share.items():
        v = round(m * s * rnd.uniform(.85, 1.15)); left -= v; rows.append(f'2026-11-30,{day},{t},{v}')
    other = round(left * .6); rows += [f'2026-11-30,{day},Other topics,{other}', f'2026-11-30,{day},No topic,{left - other}']
(here / 'topics.csv').write_text('snapshot_date,date_utc,topic,mentions\n' + '\n'.join(rows) + '\n')
