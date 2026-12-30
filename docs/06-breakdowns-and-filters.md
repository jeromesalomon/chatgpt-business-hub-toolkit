# 6. Breakdowns and filters (local listings only)

Two parameters the dashboard never sends, found through the API's validation messages.

```json
{
  "start_date": "2026-10-23",
  "end_date": "2026-11-20",
  "compare_previous": false,
  "latest_available": false,
  "breakdown": "platform",
  "filters": { "platforms": ["desktop_web"] }
}
```

- `breakdown`: `platform`, `surface` or `country` ("Supported values are: 'platform', 'surface', and 'country'").
- `filters`: an object with `platforms` and/or `surfaces`, each an **array of strings**. Country can be broken down, not filtered.
- On a **website profile**, both return 422: "Non-local Business Insights does not support filters or breakdowns". Key names are validated first, so `filters.url` answers `unknown_parameter` even there.
- On a **local listing**, both work, even with business verification `declined`.

## Values seen (one local listing, 11 mentions)
- `breakdown: platform` → one row, `desktop_web`.
- `breakdown: surface` → one row, `CHATGPT_ENGAGEMENT_SURFACE_LOCATION_RESPONSE`.
- `breakdown: country` → one row, `unknown`, mentions `null`, reason `country_unavailable_for_entity_shown`.
- An unknown filter value is **not refused**: it returns 0 everywhere. Use values taken from a breakdown.
- Filters apply to the daily series too and can be combined with a breakdown.

## No URL dimension
Refused filter keys: `url`, `urls`, `page`, `pages`, `path`, `page_url`, `landing_page`, `website`, `website_url`, `host`, `domain`, `country`, `countries`, `country_code(s)`, `regions`, `markets`, `locales`, `topic`, `semantic_cluster_id`, `source`, `query`. Nothing in requests, responses or interface strings points to per-page data. For pages, use your server logs.

Open question: what `platform` and `surface` cover on a listing with real traffic (app vs web, answer vs map vs sidebar).
