# 1. What each metric counts

Start here. Every number in Business Hub is easy to misread. Definitions below come from the dashboard's own help texts (quoted), the API responses, and the official help page. Observed in France, November and December 2026, on website profiles and local listings.

## What a mention is (read this first)

The dashboard tooltip says "Number of times your business appeared in ChatGPT responses, including citations." The [official help page](https://help.openai.com/en/articles/20001635-setting-up-your-business-on-chatgpt) (updated Nov 26, 2026) is narrower:

| Profile | Counts | Doesn't count |
|---|---|---|
| Website | An answer that **references the business's website** | The brand name alone ("The brand name alone doesn't count.") |
| Local listing | An answer that **shows a result for that location**, even if nobody opens it or visits the site | – |

On a website profile, read mentions as "answers that point to my site", not "answers that talk about my brand". This matches the API's attribution key, the hostname (`website_host_v2`). Brand visibility without a reference to your site is not measured anywhere in Business Hub.

## Brand insights

| API metric | Dashboard label | Definition | Website profile | Local listing |
|---|---|---|---|---|
| `entity_shown` | Mentions | Website: answer referencing the site. Local: answer showing the location. Tooltip: "Number of times your business appeared in ChatGPT responses, including citations." | yes | yes |
| `website_click` | Website clicks | "Number of recorded clicks on links to your website in ChatGPT. Clicks don't confirm website visits or conversions." | yes | yes |
| `profile_open` | Profile views | "Number of times people opened your business profile in ChatGPT." | `unsupported` | yes |
| `directions_click` | — | No help text found | — | yes |
| `call_click` | — | No help text found | — | yes |
| `menu_click` | — | No help text found | — | yes |
| `booking_button_click` | — | No help text found | — | yes |


### How to read them
- **Mentions are not people.** One person can see you several times. The local tooltip says so.
- **Clicks are not visits.** On one website, server logs found 94% of the clicks Business Hub reported over 28 days (see [9. Checking against your logs](09-checking-against-logs.md)).
- **The date is the ingestion day**, in UTC (`time_basis: source_ingestion_day`, `event_time_complete: false`), not the day of the conversation.
- **Website profiles are counted by hostname** (`reporting_scope: website`, `key_normalization_version: website_host_v2`). No URL, no page, no prompt anywhere in the responses.
- On a website profile, local-only metrics come back `unsupported`, reason `no_supported_attribution_key`.
- **Counting starts before you claim anything.** Every profile returned days from about eight weeks before it was created.

### The definition changes: check the version
`metadata.metric_definition_version` tells you which definition was used.

| Read on | Version (website profiles) |
|---|---|
| November to December 14, 2026 | `nonlocal_reference_source_day_v2` |
| December 28, 2026 | `nonlocal_reply_source_day_v3` |

Past days are recalculated. On one website, the 15 days shared by a v2 and a v3 export all went up, by 12.6% in total, with the same clicks. The name suggests a count per answer ("reply") instead of per reference. OpenAI hasn't documented it. **Only compare periods from the same export.**

## Status of each metric and each day

| Status | Meaning |
|---|---|
| `complete` | Final value |
| `observed` | Value seen so far (clicks are always `observed`) |
| `unsupported` | The metric doesn't apply to this profile |
| `unavailable` (+ `missing_dates`) | No data for that day. **Not zero.** |
| `insufficient_data` | Not enough mentions (topics) |

Seen `unavailable_reason` values: `no_supported_attribution_key`, `historical_final_message_quality` (old mention days), `coverage_unavailable` (recent mention days, seen in December), `country_unavailable_for_entity_shown` (country breakdown of mentions).

## Discovery topics
"Discovery topics are the subjects of conversations that mention your business. Topic names may change as we refine the insights experience." Details in [5. Discovery topics](05-discovery-topics.md).

- `total = matched + unmatched`.
- `other` = mentions matched to a topic outside the top 5.
- On website profiles, a day's topic total equals that day's mentions.

## Agent insights
Only if you published a business agent. They count **conversations with your agent**, not your appearances in ChatGPT. Details in [7. Agent insights](07-agent-insights.md).

| API field | Dashboard label | Definition |
|---|---|---|
| `observed_conversations` | Conversations | Conversations with your agent |
| `multi_turn_conversations` | Multi-turn conversations | Conversations with more than one exchange |
| `product_clicks` | Product clicks | "Observed clicks on product links in conversations with this agent. This does not include other outbound links or ad clicks." |
| `helpful_conversations`, `needs_improvement_conversations` | Helpful conversations, To improve | Conversation quality assessments |

## The dashboard hides low volumes
Below 15 mentions, the dashboard shows a dash ("—") instead of the numbers, no trend ("Once there are enough mentions, you'll see trends here") and no topics. The API still returns the daily counts, and topics for a single mention. Example: jerome-salomon.bcsbl.fr, 7-day view of Nov 18–24, 2026, showed "—" while the API returned 4 mentions on Nov 22.
