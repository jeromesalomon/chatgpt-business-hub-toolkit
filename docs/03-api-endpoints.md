# 3. The API behind the dashboard

Undocumented, internal, changes without notice. Everything here was observed from the dashboard's own requests in November and December 2026. Use it on your own profiles, from your own logged-in session.

## Two backends, two header rules

| Prefix | Used for | `x-openai-use-sheep: 1` |
|---|---|---|
| `https://chatgpt.com/backend-api/chat/frontend/v1/business-profiles/…` (and `v2`) | Profiles, insights, topics, verification, website access, members | **Required.** Without it every route answers `404 {"detail":"Not Found"}` |
| `https://chatgpt.com/backend-api/shopping/business-profiles/…` | Agent Builder, agent insights, product feeds, Shopify | **Must be absent.** With it every route answers `404` with an empty body |

Other headers the page sends: `Authorization: Bearer <session token>`, `ChatGPT-Account-ID`, `oai-device-id`, `oai-did`, `oai-language`, `originator: Codex Browser`, `x-openai-web-frontend: codex_webview`, `x-openai-codex-window-type: browser`.

**Easiest and most robust:** reuse a request the page already made (that's what `scripts/bh-export.js` does) instead of rebuilding headers by hand. Never share a copied request: it contains your session token.

Errors use the OpenAI format (`unknown_parameter`, `invalid_value`, `invalid_type`), and the messages sometimes name valid values ("Supported values are…", "Did you mean 'filters'?"). That is how the hidden parameters were found.

## Read endpoints (`/chat/frontend/v1/business-profiles`)

| Method | Path | Returns |
|---|---|---|
| GET | `/presence` | Whether the account has profiles |
| GET | `?limit=50` | Your profiles and their IDs |
| GET | `/search?query=&limit=16&include_local=true` | Local directory entries and existing profiles |
| POST | `/resolve` | Claim state of a local entry |
| GET | `/{id}/manager?consistency=relaxed-v1&projection=dashboard&include_pending_creation=true` | Profile state, fields, revisions, your role |
| GET | `/{id}/manager/business-verification` | Verification status |
| POST | `/{id}/insights` | Brand metrics ([4](04-insights-api.md)) |
| POST | `/{id}/insights/discovery-topics` | Topics ([5](05-discovery-topics.md)) |
| GET | `/{id}/website-crawl` | "Website access" status ([8](08-website-access.md)) |
| GET | `/{id}/ad-accounts?view=linked` | Linked ad account |
| GET | `/v2/{id}/members?tenant_management_capability=v1` | Members |
| POST | `/{id}/share-links` (body `{}`) | Share link, if any |

## Agent endpoints (`/shopping/business-profiles/{id}/agent-builder`)

| Method | Path | Returns |
|---|---|---|
| GET | `/insights/target` | `business_agent_id` |
| GET | `/insights?start_date&end_date&business_agent_id` | Conversations, multi-turn, product clicks |
| GET | `/insights/intents?window_days&business_agent_id` | Customer topics |
| GET | `/insights/quality?start_date&end_date&business_agent_id` | Helpful / needs improvement |
| GET | `/insights/improvements?window_days&business_agent_id` | Suggestions report |
| GET | `/v2?include_preparation=true` | Agent configuration (instructions, starters, status) |
| GET | `/industry-eligibility`, `/verification` | Eligibility and verification |

Details in [7. Agent insights](07-agent-insights.md).

## Write endpoints (don't call them by script)
Seen in the code or in captures, listed so you recognize them: `creation` (actions `start_session`, `accept_session_field`, `check_session_duplicate`, `discover_session_website`), `verification-flows/*` (domain, email, phone challenges), `manager/fields/{field}`, `media/uploads`, `website-crawl/recrawl` (once per hour), `agent-builder/v2/create|prepare|publish|discard|disable`, `ad-accounts/connect`, `members`, `invitations/accept|decline`, `feeds/*`, `shopify-products/*`.

The full list of 77 paths found in the front-end code is in [`reference/endpoints.txt`](../reference/endpoints.txt).
