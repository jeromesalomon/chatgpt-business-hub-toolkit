# ChatGPT Business Hub toolkit

The endpoints behind **ChatGPT Business Hub** (`chatgpt.com/business-hub`), an export script, and the tools to chart your data and find the pages behind your mentions.

Made to be given to **Codex** or **Claude Code**: the agent reads [`AGENTS.md`](AGENTS.md) and does the work.

## Start

1. Clone this repository and open it in Codex or Claude Code.
2. Export your data: open your Business Hub insights page in Chrome, open the console, paste [`scripts/bh-export.js`](scripts/bh-export.js). It takes 2 to 4 minutes, shows its progress in the console, then saves a JSON file and CSV files. Put the JSON in this folder.
3. Put your logs in `logs/`: from your CDN if you have one, or an Oncrawl log export.
4. Ask:

```text
Import my Business Hub export, draw it day by day, and tell me which topics are moving.
```

```text
My mentions went up on November 28 and 29. Which pages are probably behind it?
```

No data at hand?

```text
Run a demo on the sample data and explain what you'd tell me if it were my website.
```

## The two endpoints that matter

Both are `POST` requests under `https://chatgpt.com/backend-api/chat/frontend/v1/business-profiles/{id}`, sent from your own logged-in session with the header `x-openai-use-sheep: 1`.

| Endpoint | Returns |
|---|---|
| `/insights` | Mentions and clicks per day |
| `/insights/discovery-topics` | Top five topics for the period, with the mentions of each |

```json
{
  "start_date": "2026-12-01",
  "end_date": "2026-12-02",
  "compare_previous": false,
  "latest_available": false
}
```

- `end_date` is excluded. One request covers 1 to 28 days.
- About **56 days** are kept, and the oldest one drops out every day.
- One request per day on `discovery-topics` gives you the topics day by day.
- There is **no URL** anywhere. That's what your logs are for.

## Documentation

1. [What each metric counts](docs/01-metrics.md), and the change of definition in December 2026
2. [Profiles and access](docs/02-profiles-and-access.md)
3. [Endpoints](docs/03-api-endpoints.md), and the [full list of paths](reference/endpoints.txt)
4. [Insights: windows, history, freshness](docs/04-insights-api.md)
5. [Discovery topics](docs/05-discovery-topics.md)
6. [Breakdowns and filters](docs/06-breakdowns-and-filters.md), for local listings
7. [Business agent and agent insights](docs/07-agent-insights.md)
8. [Website access](docs/08-website-access.md), an OAI-SearchBot visit
9. [Crossing the numbers with your logs](docs/09-checking-against-logs.md)
10. [Feature flags and what's coming](docs/10-feature-flags-and-roadmap.md)
11. [Limits and open questions](docs/11-limits-and-open-questions.md)

## Scripts

| Script | What it does |
|---|---|
| `scripts/bh-export.js` | Exports the 56 days: mentions, clicks, topics of each day. Read-only: it only talks to chatgpt.com and saves the files on your computer |
| `scripts/import_export.py` | Adds an export to your archive, without changing older rows |
| `scripts/hub_charts.py` | Draws mentions, clicks and topics day by day, in one HTML page |
| `scripts/hub_logs.py` | Reads your logs and finds the pages: visits from ChatGPT, ChatGPT-User, OAI-SearchBot |
| `analysis/analyze.py` | Text summary of one export |

Python 3.9+, no dependency. Everything runs on your machine. Your exports, archive, logs and results are in `.gitignore`.

## Before you use it

This API is internal and undocumented: it can change or stop working at any time. Use it only on your own profiles, and read [OpenAI's terms for Business Hub](https://openai.com/policies/businesses-in-chatgpt-terms/), which limit how the data can be extracted and shared.

## See also

- [Nicolas Sitter's research and export script](https://nicolassitter.com/research/chatgpt-business-hub-api-2026), the first one published
- [Business Hub Helper](https://chromewebstore.google.com/detail/business-hub-helper/jpjffkckdjbkogikbpboeblnlplgalni), a Chrome extension by Malte Landwehr that adds the click-through rate
- [ChatGPT GEO/AEO Research](https://chromewebstore.google.com/detail/chatgpt-geoaeo-research/bbfkbepgjchgngicghahedgcgjlanegd), a Chrome extension by Martín Aberastegue
- [OpenAI's help page](https://help.openai.com/en/articles/20001635-setting-up-your-business-on-chatgpt)

Found something different on your profile? Open an issue with the date, the type of profile and the fields. Remove IDs and anything personal, and never paste a request with its `Authorization` header.
