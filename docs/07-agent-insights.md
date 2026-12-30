# 7. Business agent and agent insights

## The agent
- Built in Agent Builder (`/shopping/business-profiles/{id}/agent-builder/v2`). In France it answered `403 business_agent_region_unavailable` on Nov 17, 2026, and opened on Nov 21 after an ad account was linked to the profile.
- `prepare` writes instructions and an "about" text **from your website's content**, plus conversation starters. A real example: 2,085 characters of instructions, 3 starters.
- **Creating is not publishing.** The agent stays a draft until `POST …/v2/publish` (body `{"expectedRevision": N}`), which is what the "activate" button does.
- Test it with the "Test in ChatGPT" link: `chatgpt.com/business-agent-native-preview/<gizmo>?agent=<agent>`. Previews run in `business_agent_saved_preview_v1` mode.
- In normal ChatGPT conversations, the published agent never appeared (4 prompts about the business on a free account, plus the owner's own test). The "start a chat with this business" button on business cards is behind a gate that was off (`3901769549`). Ad cards carry a `business_agent_target` field, always `null` in our captures: ads can point to an agent.

## Agent insights (the "Agent insights" tab)
All under `/backend-api/shopping/business-profiles/{id}/agent-builder/insights`, GET, **without** the `x-openai-use-sheep` header.

| Call | Parameters | Returns |
|---|---|---|
| `/target` | — | `business_agent_id`, `ad_account_id` |
| `/insights` | `start_date`, `end_date`, `business_agent_id` (required) | `observed_conversations`, `multi_turn_conversations`, `product_clicks`, `points[]`, `facts_through`, `retained_from`, `coverage`, `traffic_scope` |
| `/insights/intents` | `window_days` (integer ≤ 30, required), `business_agent_id` | Customer topics: `intents[]` with `intent_id`, `agent_conversations`, `multi_turn_conversations` (paginated by 5 in the page) |
| `/insights/quality` | `start_date`, `end_date`, `business_agent_id` | `helpful_conversations`, `needs_improvement_conversations` |
| `/insights/improvements` | `window_days`, `business_agent_id` | `status`, `report_date`, `window_days: 7`, `suggestions[]`, `expires_at` |

## How it differs from brand insights
| | Brand insights | Agent insights |
|---|---|---|
| Counts | Your appearances in answers | Conversations with your agent |
| Freshness | Daily, previous day | **Hourly**, about 3 hours behind (`facts_through`) |
| History | 56 days | **30 days**, rolling by the hour (`retained_from`) |
| Topics | Fixed top 5 | Customer topics, paginated |
| Breakdowns | Local only | None: `traffic_scope` always `all` (ads + organic); extra parameters are silently ignored |
| Windows | 1–28 days | 1-day works, 60 days refused (400 "Choose a supported reporting period and filter"); topics 1–30 days |

With no data: `quality` → 422 `agent_quality_no_assessments`; `intents` → 422 `agent_topics_not_published`; `improvements` → `status: unavailable`.

## Branded queries?
No query or prompt text anywhere: the page code only handles counts and topic IDs, and the chat UI tells users "This chat remains private. [Business] can only see overall insights about how its AI agent is doing." Customer topics are the closest thing to aggregated brand demand, but only for people who reached your agent.

Not yet observed: an agent with data, and whether preview conversations are counted.
