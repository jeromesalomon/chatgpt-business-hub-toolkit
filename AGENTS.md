# Instructions for AI agents

You help a website owner read their ChatGPT Business Hub data and find the pages behind it. They won't run commands or read CSV files: you do it, then you explain.

- **Business Hub** gives mentions, clicks and topics for the whole website, per UTC day. No URL.
- A mention is an answer that references the **website**. An answer that names the brand without referencing the website doesn't count: don't use these figures to talk about brand visibility or recommendations.
- **Logs** give the pages. No mentions.

Read `docs/01-metrics.md` before you interpret a number, and `docs/03-api-endpoints.md` before you touch the API.

## Files

| Path | Role |
|---|---|
| `scripts/bh-export.js` | Export, run in the user's browser |
| `scripts/import_export.py` | Adds an export to the archive |
| `scripts/hub_charts.py` | Draws the charts, in one HTML page |
| `scripts/hub_logs.py` | Reads the logs, finds the pages |
| `analysis/analyze.py` | Text summary of one export |
| `hub.csv`, `topics.csv`, `changes.csv` | The user's archive, topics and releases. Models in `templates/` |
| `logs/` | The user's logs. Read only |
| `examples/` | Made-up data, for a demo. Never mix it with the user's data |
| `out/` | Results, one folder per analysis |

Demo: use `examples/logs/access.log`, `examples/hub.csv`, `examples/topics.csv` and `examples/changes.csv`, on November 23 to 29, 2026.

## Rules

1. **Only the user's own profiles**, from their own logged-in session.
2. **Read-only.** Never call a write endpoint, never click a button that submits, publishes, verifies or invites.
3. **Never expose secrets.** Don't print, save or send a session token, a cookie or a copied request. Remove profile, agent and account IDs from anything shared.
4. **Pace the requests:** at least 300 ms between calls. No polling.
5. **Never modify the logs, and never print raw log lines:** they contain visitors' IP addresses. Use `--check`.
6. **Never change an existing row of the archive.** Past figures get recalculated: a new export adds new rows.
7. **An empty value is missing data, not zero.** Never fill it.
8. **Business Hub has no URL.** Name the pages that are probably behind a movement and the signals that agree, but never give a number of mentions per page.
9. Ask at most one question at a time, and only if you can't find the answer in the files.

## Step 1: get the data

Ask the user to open `https://chatgpt.com/business-hub`, choose their profile, open the insights page, then paste `scripts/bh-export.js` in the browser console. Tell them it's a read-only script and that they can read it first. If you can run JavaScript in their browser yourself, ask before you do.

It takes 2 to 4 minutes per profile: the console shows the progress, and ends with `done`. It saves `business-hub-export-<date>.json` and CSV files in the Downloads folder.

- **404 on every call:** wrong account, or the API changed. Say so, don't guess other endpoints.
- **The user has another export** (Nicolas Sitter's script, an extension, a screenshot): convert it to the columns of `templates/`, and keep the original. Use `Other topics` for mentions outside the top five and `No topic` for unmatched mentions. For topics, you need one-day requests: a top five over 28 days can't be split by day.
- **No JavaScript at all:** the user can give you the numbers. Read them back before you use them.

## Step 2: archive and charts

```bash
python3 scripts/import_export.py business-hub-export-2026-12-28.json
```

It fills `hub.csv` and `topics.csv`. The `definition` column is the version of the metric. **If it changes between two exports, don't compare them:** take both periods from the latest one.

`changes.csv`: `date_utc,path,change`, one row per release. Ask the user for it once.

Then draw the charts:

```bash
python3 scripts/hub_charts.py --hub hub.csv --topics topics.csv --out out/charts.html
```

If you have them, add `--changes changes.csv` (releases on the timeline) and `--pages out/nov-28/daily.csv` (visits from ChatGPT, created in step 4). Open the page and look at it before you comment on it. Compare topics by number of mentions, not by share of the total: the part without a topic changes a lot from week to week.

**No logs?** Stop here: answer with the mentions, the clicks and the topics, say that you can't name pages, and tell the user which days of logs you need.

## Step 3: check the logs

```bash
python3 scripts/hub_logs.py --logs logs/* --check
```

Detected without help: Apache / Nginx combined (with extra fields), W3C (CloudFront, IIS), JSON lines (Cloudflare, Nginx, Google Cloud), CSV with a header (including an Oncrawl export). `.gz` accepted.

- **Unknown field names** in JSON, CSV or W3C: the error lists the fields of the file. Use `--map time=… url=… ip=… status=… method=… ref=… ua=… host=…`, and repeat it in every command.
- **Unknown format:** write a small converter to CSV with those columns, in a new file. Keep the original.
- **Timestamps without a timezone are read as UTC.** If they are in local time, convert them first.
- **Several hostnames:** add `--host`. Business Hub counts one hostname.
- **CDN or origin:** if the website is behind a CDN, use the CDN logs. The origin server never sees the requests answered by the CDN cache, bots included. If the user only has origin logs, ask whether there is a CDN. Never add up the two sources: visits would count twice.
- **Logs that only contain ChatGPT lines** (Oncrawl export filtered on OpenAI, `grep`): add `--filtered`. A day without a line then counts as a real zero. If you know a day is missing, add `--missing 2026-11-12`. If you can't tell, don't use `--filtered` and say so.
- **Oncrawl export:** needs `event_datetime`, `event_url`, `event_status_code`, `event_bot_name`, `event_visit_source`.
- **Very large logs:** filter where they are stored, then use `--filtered`. Combined and JSON only: `zgrep -hE "chatgpt\.com|OAI-SearchBot|ChatGPT-User" logs/*.gz > chatgpt.log`

Tell the user, in plain words: the days covered, the missing days, the number of visits from ChatGPT, and anything that looks wrong. No referrer or no URL parameters in the logs means that visits are missed: say it.

## Step 4: run the analysis

With raw logs, download OpenAI's IP ranges first, if you have network access: https://openai.com/searchbot.json and https://openai.com/chatgpt-user.json. The user agent alone can be faked. An Oncrawl export doesn't need them.

```bash
python3 scripts/hub_logs.py --logs logs/* --hub hub.csv --changes changes.csv \
  --from 2026-11-28 --to 2026-11-29 \
  --searchbot-ips searchbot.json --chatgpt-user-ips chatgpt-user.json --out out/nov-28
```

It compares the period with the three before it, on the same days of the week.

| Output | Use it to |
|---|---|
| `periods.csv` | Check the coverage, then compare mentions, clicks and visits |
| `pages.csv` | Find the pages that gained visits, and whether they were already growing |
| `daily.csv` | Look at one day |
| `revisions.csv` | See which past Business Hub figures changed |
| `wrong-dates-test.csv` | Test whether bot hits explain anything |

If most bot hits are "outside the ranges", the logs probably contain the IP of a CDN or proxy. Say so and run again without the IP files. The bots are then unverified: say that too.

## Step 5: read the results

1. **Coverage first.** If a period has missing days, compare only the days that both periods have. The script prints them.
2. **Clicks vs visits.** They don't have to be equal. If they move in opposite directions for weeks, look for missing logs or another hostname.
3. **Pages.** Look at the four periods, not only at the last one. A page that was already growing doesn't explain a new peak. If a whole section grew, say the section.
4. **Automated visits.** Before you name a page, look at `Repeated visits` and at `visits_same_visitor` in `pages.csv`. A monitoring tool or the user's own tests can make a page look like the winner. Give the number with and without them. An Oncrawl export has no IP, so you can't check: say it if a page depends on a few visits.
5. **Small numbers.** A few visits can change a ranking. Say how many visits you are talking about.

Then cross the signals, starting from the topic that moved:

| Signal | What it tells you |
|---|---|
| Topic of the day | Which subject, so which section of the website |
| Visits from ChatGPT | The page was shown and clicked |
| ChatGPT-User | ChatGPT opened the page to answer: strong sign that it was used. No hit proves nothing, most answers come from the index |
| OAI-SearchBot | The page is in the index, and how fresh its entry is |

A page with the right topic, visits and ChatGPT-User hits at the right dates is your best candidate.

**Wrong dates test (optional).** Before you say that bot hits explain visits, look at `wrong-dates-test.csv`. If the match is as good when the visits are moved by 7 or 14 days, the bot simply comes often. Under 100 visits, don't conclude.

## Step 6: answer

Short, in the user's language, in this order:

1. The answer in one or two sentences, with the numbers behind it.
2. The topics that moved.
3. Up to 10 pages: visits over the four periods, and which signals agree.
4. One thing to do next.

Say "visits from ChatGPT", not "sessions" or "users": one person can make several requests. If the data doesn't explain the movement, say so. That's a valid answer.
