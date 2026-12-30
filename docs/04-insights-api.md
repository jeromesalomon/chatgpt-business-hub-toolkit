# 4. Insights: history, windows and freshness

`POST /backend-api/chat/frontend/v1/business-profiles/{id}/insights`

```json
{
  "start_date": "2026-10-24",
  "end_date": "2026-11-21",
  "compare_previous": true,
  "latest_available": true
}
```

## Rules
- **Windows of 1 to 28 days.** Dates are UTC, `end_date` is excluded. Longer windows: 422 "Provide both UTC dates or neither, with a range of 1 to 28 days and supported filters". An `end_date` after today is refused too.
- **About 56 days kept, rolling.** Each series keeps 56 days; the oldest day drops out every day. `metadata.available_start_date` gives today's start. Two back-to-back 28-day windows get everything. Readings: Sep 21 on Nov 16, Sep 22 on Nov 17, Sep 26 on Nov 21, Sep 28 on Nov 24 (2026).
- **The dashboard started with 7 or 28 days.** A [custom date selector](https://www.seroundtable.com/chatgpt-business-hub-insights-custom-dates-42738.html) appeared around December 11, 2026. The API serves any slice of the 56 days, 28 days at a time.
- **Day by day.** `timeseries[]` gives each day and each metric with its status. 1-day windows work.
- **Published once a day**, usually between 02:00 and 04:20 UTC. The last day can be announced but not ready (`source_hours_not_ready`). Read `source_data_through`, `missing_dates` and metric status alongside `published_at`.
- `latest_available: true` requests the latest window. Check the returned dates and covered days for each metric. `compare_previous: true` adds the previous period (`previous_event_count`, `previous_covered_days`, `percent_change`).
- **Gaps are not zeros.** Several profiles had no mention data for Sep 30 – Oct 7, or for six days between December 19 and 27, but clicks for those days. Old days can be `unavailable` with reason `historical_final_message_quality`.

If you want more than 56 days, export regularly (at least every eight weeks).

## Response, main fields

| Field | Example | Notes |
|---|---|---|
| `analytics_scope` | `non_local` / `local` | Profile kind |
| `identity.reporting_scope` | `website` | Website profiles |
| `identity.reporting_website_label` | `example.com` | Host, without `www` |
| `identity.historical_scope` | `current_verified_website` | |
| `entity_lookup_id` | `null` / `lbe1_…` | Local directory entry |
| `summary[]` | per metric | `event_count`, `status`, `covered_days`, `previous_*`, `unavailable_reason` |
| `timeseries[]` | per day | `date`, `metrics[]` |
| `breakdown`, `breakdown_dimension` | `[]`, `null` | Filled when you ask for a breakdown ([6](06-breakdowns-and-filters.md)) |
| `metadata.metric_definition_version` | `nonlocal_reply_source_day_v3` / `local_recorded_daily_events_v1` | Was `nonlocal_reference_source_day_v2` until December ([1](01-metrics.md)) |
| `metadata.time_basis` | `source_ingestion_day` | |
| `metadata.published_at`, `source_data_through` | | Freshness |
| `metadata.missing_dates`, `previous_missing_dates` | | Days without data |

## Request parameters
Accepted: `start_date`, `end_date`, `compare_previous`, `latest_available`, `breakdown`, `filters` (object). Refused as unknown: `breakdown_dimension`, `dimension`, `group_by`, `metrics`, `surface`, `country`, `topic_id`, `semantic_cluster_id`, and every URL-like key tried.
