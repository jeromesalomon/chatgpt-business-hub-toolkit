# 5. Discovery topics

`POST /backend-api/chat/frontend/v1/business-profiles/{id}/insights/discovery-topics`, same body as insights (`start_date`, `end_date`, `compare_previous`, `latest_available`).

## What you get
- A **fixed top 5** of topics: `semantic_cluster_id` (`asst-semc-NNN`), `semantic_cluster_label`, `mention_count`, `previous_mention_count`.
- `total_mention_count = matched_mention_count + unmatched_mention_count`; `other_mention_count` = matched mentions outside the top 5.
- `metric_definition_version: business_assistant_topics_v1`.
- `status`: `available`, `unavailable` (no data), `insufficient_data` (no mention matched a topic that day).

## Rules
- **The request body is closed.** Every extra key answers 400 `unknown_parameter`, including `limit`, `top_n`, `cursor`, `breakdown` and `filters` (even on local listings). Windows of 1 to 28 days.
- **Use 1-day windows** to get each day's top 5.
- **Own calendar.** Inspect `metadata.effective_start_date`, `effective_end_date_exclusive` and `covered_dates` alongside the requested dates. Topics arrive a few days after mentions. A 28-day request can return `unavailable` when some of its days are missing, while one-day requests recover the others.
- **The dashboard shows topics only from 15 matched mentions.** The API returned a topic for a single mention.
- **Topics can cover days that are missing from the mentions.** On one profile, four days without mention data in December had a topic total. It's useful to see what happened, but don't mix the two series: these totals may be incomplete.
- On website profiles, when both exist, a day's topic total equals that day's mentions. On local listings it doesn't always.

## Read them day by day
Over 28 days, you get one top 5. With one request per day, you see which topics move. On one website, total mentions went down 8% in five weeks: one topic was stable, one went up 23% and one lost 56% of its mentions.

- Compare the **number of mentions** per topic, not the share of the total. The part without a topic went from 9% to 34% depending on the week.
- A topic outside the top 5 of a day is hidden in `other` that day: small topics come and go.
- Some websites get 80% or more of mentions without a topic. The taxonomy looks built for consumer questions.
- IDs seen go up to `asst-semc-1036`, which suggests a shared taxonomy of about a thousand topics. No full list was found.

Topic labels seen include: "DNS, hosting and site verification", "Software integrations and configuration", "Website and product copywriting", "Business vendors and service comparisons", "Local activities, classes and venues", "Gift ideas and personal touches".
