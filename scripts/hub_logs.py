#!/usr/bin/env python3
"""Match ChatGPT Business Hub numbers with your server logs, page by page.

Python 3.9+, no dependency. Reads files, writes CSVs, sends nothing.

Check your log format first:
  python3 hub_logs.py --logs access.log --check

Then run it (dates are UTC, both included):
  python3 hub_logs.py --logs logs/*.gz --hub hub.csv --from 2026-11-28 --to 2026-11-29

Formats, detected file by file (.gz accepted):
  - Apache / Nginx "combined", with or without extra fields
  - W3C: CloudFront, IIS (files with a "#Fields:" line)
  - JSON, one object per line: Cloudflare, Nginx JSON, Google Cloud...
  - CSV with a header, including an Oncrawl log export
Other field names? --map time=ts url=request_url ip=client status=code method=verb ref=referer ua=agent host=site
"""
import argparse, bisect, csv, gzip, ipaddress, json, os, re, sys
from array import array
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timedelta, timezone
from hashlib import blake2b
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

COMBINED = re.compile(r'^(.*?)\[([^\]]+)\] "(\S+) (\S+)[^"]*" (\d{3}) \S+(.*)$')
QUOTED = re.compile(r'"((?:[^"\\]|\\.)*)"')
ASSET = re.compile(r'\.(css|js|mjs|map|png|jpe?g|gif|svg|webp|avif|ico|woff2?|ttf|eot|mp4|webm|mp3|xml|txt|json|pdf|zip)$', re.I)
BOT = re.compile(r'bot\b|crawl|spider|slurp|ChatGPT-User|curl|wget|python|headless|preview|externalhit', re.I)
KEEP = ('chatgpt.com', 'chat.openai.com', 'OAI-SearchBot', 'ChatGPT-User', 'openai')
KINDS = ('chatgpt_user', 'searchbot')
DAY = timedelta(days=1)

# Field names seen in common log formats, lower case. The first one present wins.
NAMES = {
    'time': 'event_datetime edgestarttimestamp time_iso8601 time_local @timestamp timestamp datetime date_time time',
    'url': 'event_url clientrequesturi request_uri httprequest.requesturl cs-uri-stem requesturi request_url url uri path',
    'query': 'cs-uri-query query_string querystring',
    'request': 'request',
    'ip': 'clientip remote_addr httprequest.remoteip c-ip client_ip remote_ip ip',
    'status': 'event_status_code edgeresponsestatus httprequest.status sc-status status_code statuscode status',
    'method': 'clientrequestmethod request_method httprequest.requestmethod cs-method requestmethod method',
    'ref': 'event_referer clientrequestreferer http_referer httprequest.referer cs(referer) referer referrer',
    'ua': 'clientrequestuseragent http_user_agent httprequest.useragent cs(user-agent) user_agent useragent user-agent',
    'host': 'clientrequesthost x-host-header cs-host cs(host) http_host host',
    'bot_name': 'event_bot_name',
    'visit_source': 'event_visit_source',
}


def opener(path):
    return (gzip.open if str(path).endswith('.gz') else open)(path, 'rt', encoding='utf-8-sig', errors='replace')


def to_utc(v, tz=timezone.utc):
    """Apache dates, ISO 8601, or Unix time in s / ms / us / ns."""
    v = v.strip()
    if re.fullmatch(r'\d{9,19}(\.\d+)?', v):
        n = float(v)
        while n > 1e11:
            n /= 1000
        return datetime.fromtimestamp(n, timezone.utc)
    if v[2:3] == '/':
        return datetime.strptime(v, '%d/%b/%Y:%H:%M:%S %z').astimezone(timezone.utc)
    v = re.sub(r'\.\d+', '', v.replace('Z', '+00:00'))
    v = re.sub(r' ?([+-]\d\d):?(\d\d)$', r'\1:\2', v)
    d = datetime.fromisoformat(v)
    return (d if d.tzinfo else d.replace(tzinfo=tz)).astimezone(timezone.utc)


def flatten(d):
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out.update({f'{k}.{a}'.lower(): b for a, b in v.items()})
        else:
            out[k.lower()] = v
    return out


def pick(fields, custom):
    low = [f.strip().lower() for f in fields]
    cols = {}
    for name, options in NAMES.items():
        if name in custom:
            if custom[name].lower() in low:
                cols[name] = custom[name].lower()
        else:
            hit = next((o for o in options.split() if o in low), None)
            if hit:
                cols[name] = hit
    return cols


class Reader:
    """Detects the format of one file, then turns its lines into dicts."""

    def __init__(self, path, custom):
        self.custom, self.cols, self.index, self.sep, self.fields = custom, {}, {}, None, []
        self.kind = None
        with opener(path) as f:
            for i, line in enumerate(f):
                if line.startswith('#Fields:'):
                    self.kind = 'W3C'
                    self.header(line)
                elif line.strip() and not line.startswith('#'):
                    if self.kind is None:
                        self.detect(line)
                    break
                if i > 50:
                    break

    def detect(self, line):
        if line.lstrip().startswith('{'):
            try:
                self.fields = list(flatten(json.loads(line)))
                self.kind, self.cols = 'JSON lines', pick(self.fields, self.custom)
                return
            except ValueError:
                pass
        if COMBINED.match(line):
            self.kind = 'combined'
            return
        for sep in ';\t,':
            row = next(csv.reader([line], delimiter=sep))
            cols = pick(row, self.custom)
            if 'time' in cols and ('url' in cols or 'request' in cols):
                self.kind, self.sep, self.cols = 'CSV', sep, cols
                self.index = {c.strip().lower(): i for i, c in enumerate(row)}
                return

    def header(self, line):
        names = self.fields = line.split()[1:]
        self.cols = pick(names, self.custom)
        self.index = {n.lower(): i for i, n in enumerate(names)}

    def missing(self):
        if self.kind == 'combined':
            return []
        need = [n for n in ('time', 'status') if n not in self.cols]
        if not {'url', 'request'} & set(self.cols):
            need.append('url')
        if not {'ua', 'bot_name'} & set(self.cols):
            need.append('ua')
        return need

    def stamp(self, line):
        """Date part only, cheap enough to run on every line."""
        if self.kind == 'combined':
            i = line.find('[')
            return line[i + 1:line.find(']', i)]
        if self.kind == 'JSON lines':
            m = re.search(r'"%s"\s*:\s*"?([^",}]+)' % re.escape(self.cols['time']), line, re.I)
            return m[1] if m else ''
        if self.kind == 'W3C':
            c = line.split()
            d = self.index.get('date')
            t = c[self.index[self.cols['time']]]
            return f'{c[d]} {t}' if d is not None else t
        return next(csv.reader([line], delimiter=self.sep))[self.index[self.cols['time']]]

    def record(self, line):
        if self.kind == 'combined':
            m = COMBINED.match(line)
            if not m:
                return None
            q = QUOTED.findall(m[6])
            return {'time': m[2], 'method': m[3], 'url': m[4], 'status': m[5], 'ref': q[0] if q else '', 'ua': q[1] if len(q) > 1 else '',
                    'ip': next((w for w in re.split(r'[\s,]+', m[1]) if is_ip(w)), '')}
        if self.kind == 'JSON lines':
            d = flatten(json.loads(line))
            get = d.get
        else:
            c = line.split() if self.kind == 'W3C' else next(csv.reader([line], delimiter=self.sep))
            get = lambda k: c[self.index[k]] if k in self.index and self.index[k] < len(c) else ''
        r = {n: str(get(k) if get(k) is not None else '') for n, k in self.cols.items()}
        r['time'] = self.stamp(line) if self.kind == 'W3C' else r['time']
        if self.kind == 'W3C':
            r['ua'] = unquote(unquote(r.get('ua', ''))).replace('+', ' ')
            r['ref'] = unquote(r.get('ref', ''))
        if 'url' not in r:
            p = r['request'].split()
            r['method'], r['url'] = (p[0], p[1]) if len(p) > 1 else ('', '')
        if r.get('query') not in (None, '', '-') and '?' not in r['url']:
            r['url'] += '?' + r['query']
        return r


def is_ip(v):
    try:
        return bool(ipaddress.ip_address(v))
    except ValueError:
        return False


def networks(path):
    if not path:
        return None
    data = json.loads(Path(path).read_text())
    return [ipaddress.ip_network(v) for p in data['prefixes'] for v in p.values()]


def in_networks(ip, nets, cache):
    if ip not in cache:
        cache[ip] = False
        if is_ip(ip):
            a = ipaddress.ip_address(ip)
            cache[ip] = any(a.version == n.version and a in n for n in nets)
    return cache[ip]


def is_chatgpt(host):
    return any(host == h or host.endswith('.' + h) for h in ('chatgpt.com', 'chat.openai.com'))


def classify(r):
    """'chatgpt_user', 'searchbot', 'ref', 'utm', 'source' or None."""
    if r.get('bot_name'):
        return {'openai_search_bot': 'searchbot', 'openai_chat_gpt_user': 'chatgpt_user'}.get(r['bot_name'])
    if 'visit_source' in r:
        return 'source' if r['visit_source'] == 'openai' else None
    ua = r.get('ua', '')
    if 'OAI-SearchBot' in ua:
        return 'searchbot'
    if 'ChatGPT-User' in ua:
        return 'chatgpt_user'
    if BOT.search(ua):
        return None
    if is_chatgpt((urlsplit(r.get('ref', '')).hostname or '').lower()):
        return 'ref'
    if 'chatgpt.com' in parse_qs(urlsplit(r['url']).query).get('utm_source', []):
        return 'utm'
    return None


def read_file(job):
    """Runs in its own process. Keeps times and paths about ChatGPT, never whole lines."""
    path, custom, nets, host = job
    rd = Reader(path, custom)
    days, stats, coarse, ips = set(), Counter(), {}, {}
    arrivals, bots = Counter(), {k: defaultdict(lambda: array('q')) for k in KINDS}
    if rd.kind is None or rd.missing():
        return path, rd.kind, rd.missing() if rd.kind else None, days, stats, arrivals, {}, None
    sample = None
    with opener(path) as f:
        for n, line in enumerate(f):
            if line.startswith('#'):
                if line.startswith('#Fields:'):
                    rd.header(line)
                continue
            if not line.strip() or (n == 0 and rd.kind == 'CSV'):
                continue
            stats['lines'] += 1
            try:
                stamp = rd.stamp(line)
                key = stamp[:-4] if stamp.isdigit() else stamp[:13] if stamp[2:3] != '/' else stamp[:14]
                if key not in coarse:
                    coarse[key] = to_utc(stamp).date()
                days.add(coarse[key])
                if sample is not None and not any(k in line for k in KEEP):
                    continue
                r = rd.record(line)
                if sample is None:
                    sample = {k: v[:90] for k, v in r.items() if k != 'ip'}
                    sample['ip'] = 'found' if is_ip(r.get('ip', '')) else 'not found'
                    q = urlsplit(r['url'])
                    sample['url'] = q.path[:80] + (f" (parameters: {', '.join(parse_qs(q.query, keep_blank_values=True))})" if q.query else '')
                    sample['ref'] = urlsplit(r.get('ref', '')).hostname or '-'
                    sample.pop('query', None), sample.pop('request', None)
                u = urlsplit(r['url'])
                p = u.path.rstrip('/') or '/'
                if r['status'] != '200' and classify(r):
                    stats['ChatGPT lines with another status than 200, left out'] += 1
                if r['status'] != '200' or r.get('method') not in (None, '', 'GET') or ASSET.search(p):
                    continue
                h = (u.hostname or r.get('host') or '').lower().split(':')[0]
                if host and h and h != host:
                    continue
                if host and not h:
                    stats['no host in the logs, --host ignored'] += 1
                kind = classify(r)
                if kind is None:
                    continue
                t = int(to_utc(r['time']).timestamp())
                if kind in KINDS:
                    if is_ip(r.get('ip', '')) and not ipaddress.ip_address(r['ip']).is_global:
                        stats['bot hits with a private or reserved IP'] += 1
                    if nets[kind] is not None and is_ip(r.get('ip', '')) and not in_networks(r['ip'], nets[kind], ips.setdefault(kind, {})):
                        stats[f'{kind} hits outside the published IP ranges, dropped'] += 1
                        continue
                    if nets[kind] is not None and not is_ip(r.get('ip', '')):
                        stats[f'{kind} hits without an IP, not checked'] += 1
                    stats[f'{kind} hits kept'] += 1
                    bots[kind][p].append(t)
                else:
                    who = blake2b(f"{r['ip']}|{r.get('ua', '')}".encode(), digest_size=8).digest() if is_ip(r.get('ip', '')) else None
                    arrivals[(t, p, kind, blake2b(line.strip().encode(), digest_size=8).digest(), who)] += 1
            except (ValueError, IndexError, KeyError, TypeError):
                stats['unreadable lines'] += 1
    return path, rd.kind, [], days, stats, arrivals, {k: dict(v) for k, v in bots.items()}, sample


def load(a):
    """Overlapping files (log rotation) count once: arrivals by whole line, bot hits by second and URL."""
    custom = dict(m.split('=', 1) for m in a.map or [])
    if set(custom) - set(NAMES):
        sys.exit(f'--map accepts: {", ".join(NAMES)}')
    nets = {'searchbot': networks(a.searchbot_ips), 'chatgpt_user': networks(a.chatgpt_user_ips)}
    files = [p for p in a.logs if Path(p).is_file() and not Path(p).name.startswith(('README', '.'))]
    if not files:
        sys.exit('No log file found.')
    jobs = [(p, custom, nets, (a.host or '').lower()) for p in files]
    if a.jobs > 1 and len(jobs) > 1:
        with ProcessPoolExecutor(min(a.jobs, len(jobs))) as ex:
            results = list(ex.map(read_file, jobs))
    else:
        results = [read_file(j) for j in jobs]
    days, stats, merged, bots = set(), Counter(), Counter(), {k: {} for k in KINDS}
    for path, kind, missing, d, s, arr, b, sample in results:
        if kind is None or missing:
            found = Reader(path, custom).fields if kind else []
            if os.path.getsize(path):
                sys.exit(f'{path}: ' + (f'{kind} format, but no field found for: {", ".join(missing)}. Fields in this file: {", ".join(found)}. Use --map.' if kind else 'format not recognized. See --help.'))
            continue
        if a.check:
            print(f'\n{path}\n  format: {kind}, {s["lines"]:,} lines, {s["unreadable lines"]:,} unreadable')
            print(f'  days (UTC): {min(d)} to {max(d)}' if d else '  no date found')
            print(f'  ChatGPT-User {s["chatgpt_user hits kept"]:,}, OAI-SearchBot {s["searchbot hits kept"]:,}, visits from ChatGPT {sum(arr.values()):,}')
            print('  first line read as: ' + ', '.join(f'{k}={v!r}' for k, v in (sample or {}).items()))
            optional = {'method': "can't leave out POST requests", 'ref': 'visits without a UTM are missed', 'host': "can't check the hostname", 'ip': "can't verify the bots or spot automated visits"}
            for name, effect in optional.items():
                if not (sample or {}).get(name) and not (name == 'ref' and 'visit_source' in (sample or {})) or name == 'ip' and (sample or {}).get('ip') == 'not found':
                    print(f'  no {name} in these logs: {effect}')
        days |= d
        stats.update(s)
        for k, n in arr.items():
            merged[k] = max(merged[k], n)
        for k in KINDS:
            for p, ts in b.get(k, {}).items():
                if p in bots[k]:
                    x, y = Counter(bots[k][p]), Counter(ts)
                    bots[k][p] = array('q', (x | y).elements())
                else:
                    bots[k][p] = ts
    for k in KINDS:
        bots[k] = {p: array('q', sorted(ts)) for p, ts in bots[k].items()}
    arrivals = sorted(((datetime.fromtimestamp(t, timezone.utc), p, kind, who) for (t, p, kind, _, who), n in merged.items() for _ in range(n)), key=lambda x: x[:3])
    if a.filtered and days:
        days = set(span(min(days), max(days))) - set(a.missing or [])
    return arrivals, bots, stats, days


def read_csv(path):
    if not path:
        return []
    with open(path, newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def number(v):
    v = (v or '').strip()
    return int(v) if v else None


def write(path, header, rows):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(['' if c is None else c for c in r] for r in rows)


def span(a, b):
    return [a + DAY * i for i in range((b - a).days + 1)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--logs', nargs='+', required=True)
    ap.add_argument('--check', action='store_true', help='show how each file is read, then stop')
    ap.add_argument('--map', nargs='+', metavar='NAME=FIELD', help='your field names, for JSON, CSV and W3C logs')
    ap.add_argument('--host', help='keep one hostname, if your logs contain several')
    ap.add_argument('--filtered', action='store_true', help='the logs only contain ChatGPT lines: a day without a line is a real zero')
    ap.add_argument('--missing', nargs='+', type=date.fromisoformat, metavar='DAY', help='with --filtered: days you know are missing')
    ap.add_argument('--jobs', type=int, default=min(4, os.cpu_count() or 1), help='files read at the same time')
    ap.add_argument('--max-pages', type=int, default=5000, help='rows in pages.csv')
    ap.add_argument('--hub', help='your archive: snapshot_date,date_utc,mentions,clicks')
    ap.add_argument('--changes', help='date_utc,path,change')
    ap.add_argument('--from', dest='start', type=date.fromisoformat)
    ap.add_argument('--to', dest='end', type=date.fromisoformat)
    ap.add_argument('--test-days', type=int, default=28, help='length of the wrong dates test, ending on --to')
    ap.add_argument('--searchbot-ips')
    ap.add_argument('--chatgpt-user-ips')
    ap.add_argument('--out', default='out')
    a = ap.parse_args()
    if not a.check and not (a.start and a.end):
        ap.error('--from and --to are required, unless you use --check')
    if not a.check and a.end < a.start:
        ap.error('--to is before --from')

    arrivals, bots, stats, log_days = load(a)
    if not log_days:
        sys.exit('No readable log line. Try --check.')
    gaps = [d for d in span(min(log_days), max(log_days)) if d not in log_days]
    if gaps:
        print(f'\nDays without any line between the first and the last ({len(gaps)}): ' + ', '.join(map(str, gaps[:20])) + ('...' if len(gaps) > 20 else ''))
    if a.check:
        return
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    print(f'Logs: {min(log_days)} to {max(log_days)} (UTC), {stats["lines"]:,} lines')
    for k, n in stats.items():
        if k != 'lines' and not k.endswith('kept'):
            print(f'  {n:,} {k}')
    if stats['unreadable lines'] > stats['lines'] * 0.05:
        print('  More than 5% of the lines are unreadable. Run --check before trusting the results.')
    for k in KINDS:
        if stats[f'{k} hits outside the published IP ranges, dropped'] > stats[f'{k} hits kept']:
            why = 'They are private or reserved IPs: a proxy, or anonymized logs.' if stats['bot hits with a private or reserved IP'] else 'The logs may contain the IP of a CDN or proxy, or these hits are fake.'
            print(f'  Most {k} hits are outside the ranges. {why}')

    # 1. Hub archive: latest snapshot per day, and what changed between snapshots
    snaps = defaultdict(dict)
    for r in read_csv(a.hub):
        snaps[date.fromisoformat(r['date_utc'])][r['snapshot_date']] = (number(r['mentions']), number(r['clicks']))
    hub = {d: s[max(s)] for d, s in snaps.items()}
    rev = []
    for d, s in sorted(snaps.items()):
        first, last = min(s), max(s)
        if first != last:
            rev.append((d, first, last, s[first][0], s[last][0], s[first][1], s[last][1]))
    if rev:
        write(out / 'revisions.csv', ['date_utc', 'first_snapshot', 'last_snapshot', 'mentions_first', 'mentions_last', 'clicks_first', 'clicks_last'], rev)
        print('\nRevisions, first snapshot vs last')
        for name, i in (('mentions', 3), ('clicks', 5)):
            both = [(r[i], r[i + 1]) for r in rev if r[i] is not None and r[i + 1] is not None]
            x, y = sum(b[0] for b in both), sum(b[1] for b in both)
            print(f'  {name}: {sum(b[0] != b[1] for b in both)} of {len(both)} shared days changed, {x:,} -> {y:,}' + (f' ({y / x - 1:+.1%})' if x else ''))

    # 2. The period and the three before it, same days of the week
    n = (a.end - a.start).days + 1
    step = DAY * (-(-n // 7) * 7)
    periods = [(a.start - step * i, a.end - step * i) for i in range(4)]
    rows, by_page = [], []
    print('\nPeriods, same days of the week')
    for s, e in periods:
        ds = span(s, e)
        covered = sum(d in log_days for d in ds)
        c = Counter(p for t, p, *_ in arrivals if s <= t.date() <= e)
        by_page.append(c if covered == n else None)
        m = [hub.get(d, (None, None))[0] for d in ds]
        k = [hub.get(d, (None, None))[1] for d in ds]
        md, kd = sum(v is not None for v in m), sum(v is not None for v in k)
        arr = sum(c.values()) if covered else None
        rows.append((s, e, sum(v or 0 for v in m) if md else None, md, sum(v or 0 for v in k) if kd else None, kd, arr, covered, n))
        show = lambda v, cov: '-' if v is None else f'{v:,}' + ('' if cov == n else f' ({cov}/{n} days)')
        print(f'  {s} to {e}: mentions {show(rows[-1][2], md)}, Hub clicks {show(rows[-1][4], kd)}, visits from ChatGPT {show(arr, covered)}')
    write(out / 'periods.csv', ['from', 'to', 'mentions', 'mention_days', 'hub_clicks', 'click_days', 'visits', 'log_days', 'days'], rows)
    if any(r[3] not in (0, n) or r[5] not in (0, n) or r[7] != n for r in rows):
        print('  Some periods are incomplete: do not compare their totals. On the days that both have:')
        for s, _ in periods[1:]:
            for i, name in enumerate(('mentions', 'Hub clicks')):
                pairs = [(hub.get(a.start + DAY * j, (None, None))[i], hub.get(s + DAY * j, (None, None))[i], a.start + DAY * j) for j in range(n)]
                pairs = [x for x in pairs if x[0] is not None and x[1] is not None]
                if 0 < len(pairs) < n:
                    print(f'    {name}, {sum(x[0] for x in pairs):,} vs {sum(x[1] for x in pairs):,} the period of {s} ({len(pairs)}/{n} days: ' + ', '.join(f'{x[2]:%a}' for x in pairs[:7]) + ')')

    signals = Counter(k for t, _, k, _ in arrivals if a.start <= t.date() <= a.end)
    ref, both = signals['ref'], signals['ref'] + signals['utm']
    if both:
        print(f'  For information, the referrer alone catches {ref} of {both} visits ({ref / both:.0%})')

    # 3. Day by day
    epoch = date(1970, 1, 1)
    dc = {'arrival': Counter(t.date() for t, *_ in arrivals)}
    for k in KINDS:
        dc[k] = Counter()
        for x in bots[k].values():
            for d, n_ in Counter(t // 86400 for t in x).items():
                dc[k][epoch + DAY * d] += n_
    all_days = span(min(log_days | set(hub)), max(log_days | set(hub)))
    write(out / 'daily.csv', ['date_utc', 'mentions', 'hub_clicks', 'visits', 'chatgpt_user', 'searchbot'],
          [(d, *hub.get(d, (None, None)), *((dc[k][d] if d in log_days else None) for k in dc)) for d in all_days])

    # 4. Page by page
    changes = defaultdict(list)
    for r in read_csv(a.changes):
        changes[urlsplit(r['path']).path.rstrip('/') or '/'].append(f"{r['date_utc']} {r['change']}")
    def ts_of(d):
        return (d - epoch).days * 86400

    last, hits = {k: {} for k in KINDS}, {k: Counter() for k in KINDS}
    for k in KINDS:
        for p, x in bots[k].items():
            i, j = bisect.bisect_left(x, ts_of(a.start)), bisect.bisect_left(x, ts_of(a.end + DAY))
            if j:
                last[k][p] = datetime.fromtimestamp(x[j - 1], timezone.utc)
            if j > i:
                hits[k][p] = j - i
    # Same visitor again and again on one page: a monitoring tool, a test, or an office behind one IP
    visitors = defaultdict(list)
    for t, p, _, who in arrivals:
        if who and a.start <= t.date() <= a.end:
            visitors[p, who].append(t)
    has_ip, repeat, robots = bool(visitors), Counter(), {}
    for (p, _), x in visitors.items():
        if len(x) >= 3:
            repeat[p] += len(x)
            steps = {(z - y).total_seconds() for y, z in zip(x, x[1:])}
            gap = timedelta(seconds=round(min(steps))) if max(steps) - min(steps) <= 5 and min(steps) >= 60 else None
            if p not in robots or robots[p][0] < len(x):
                robots[p] = (len(x), gap)

    paths = set().union(*(c for c in by_page if c), changes, *(set(+h) for h in hits.values()))
    now = by_page[0] or Counter()
    table = [(p, *((c[p] if c is not None else None) for c in by_page), hits['chatgpt_user'][p], hits['searchbot'][p], repeat.get(p, 0) if has_ip else None,
              *(last[k][p].strftime('%Y-%m-%d %H:%M') if p in last[k] else None for k in last), ' | '.join(sorted(changes[p])) if p in changes else None) for p in paths]
    table.sort(key=lambda r: (-now[r[0]], -(r[2] or 0), r[0]))
    if len(table) > a.max_pages:
        print(f'\npages.csv: first {a.max_pages:,} of {len(table):,} URLs. Change it with --max-pages.')
        table = table[:a.max_pages]
    write(out / 'pages.csv', ['path', 'visits', 'visits_prev1', 'visits_prev2', 'visits_prev3', 'chatgpt_user_hits', 'searchbot_hits', 'visits_same_visitor', 'last_chatgpt_user_utc', 'last_searchbot_utc', 'changes'], table)
    print('\nTop pages by visits from ChatGPT (period, then the three before)')
    for r in table[:8]:
        if any(r[1:5]):
            print('  ' + ' / '.join('-' if v is None else str(v) for v in r[1:5]) + f'  {r[0]}')

    if repeat:
        print('\nRepeated visits: same IP and browser, 3 times or more on one page')
        for p, (n_, gap) in sorted(robots.items(), key=lambda x: -x[1][0])[:10]:
            print(f'  {p}: {n_} of {now[p]} visits' + (f', one every {gap}' if gap else ''))
        print('  A reader who reloads, a monitoring tool or your own tests. Regular times point to a tool.')

    # 5. Wrong dates test: a hit on the same URL in the 24 h before, with real and shifted dates.
    # Shifting both ways matters: if a bot comes more and more often, going back in time always finds fewer hits.
    ts = a.end - DAY * (a.test_days - 1)
    full = log_days - {min(log_days), max(log_days)}  # first and last log days are often partial
    pool = [(t, p) for t, p, *_ in arrivals if ts <= t.date() <= a.end]

    def covered(t):
        return t.date() in full and (t - DAY).date() in full

    def matches(k, arrivals, shift):
        c = 0
        for t, p in arrivals:
            x, h = int(t.timestamp()) + 86400 * shift, bots[k].get(p, ())
            i = bisect.bisect_left(h, x)
            c += i > 0 and h[i - 1] >= x - 86400
        return c

    print(f'\nWrong dates test: {len(pool)} visits, {ts} to {a.end}')
    res = []
    print('  Each line only uses the visits that have logs on both dates.')
    for k in KINDS:
        print(f'  {k}')
        if not bots[k]:
            print('    no hit left: nothing to test')
            continue
        for s in (-14, -7, 7, 14):
            tested = [(t, p) for t, p in pool if covered(t) and covered(t + DAY * s)]
            if not tested:
                print(f'    {s:+d} days: no logs to test')
                continue
            n_, r_, w_ = len(tested), matches(k, tested, 0), matches(k, tested, s)
            res.append((k, s, n_, r_, w_))
            print(f'    {s:+d} days: real dates {r_ / n_:.0%}, wrong dates {w_ / n_:.0%} ({n_} visits)')
    write(out / 'wrong-dates-test.csv', ['bot', 'shift_days', 'visits', 'matched_real_dates', 'matched_wrong_dates'], res)
    if len(pool) < 100:
        print('  Fewer than 100 visits: read this as a hint, not a result.')
    if a.end >= max(log_days):
        print('\nYour period includes the last day of your logs, which may be incomplete.')
    print(f'\nFiles written to {out}/')


if __name__ == '__main__':
    main()
