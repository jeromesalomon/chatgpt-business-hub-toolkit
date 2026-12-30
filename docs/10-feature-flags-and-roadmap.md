# 10. Feature flags and what's coming

## Reading the flags
chatgpt.com embeds the account's Statsig evaluation in the HTML (`statsigPayload`, encoding `statsig-columns-v1`, names hashed with `djb2`): 965 gates, 170 dynamic configs and 293 layers per account in November 2026. The front-end code only contains the hashes; a Business Hub constants module (`iC84` in the Nov 17 build) maps them:

| Gate | Value (two French free accounts) | Used for |
|---|---|---|
| `1466237283` | on | Business Hub routes and the Agent insights tab |
| `2778625748` | on | Normal (owner/member) view |
| `2610731987` | off | OpenAI-internal `admin_view` |
| `2756547663` | on | Create button from search, ad-account sign-in return |
| `3962601666` | off | "Status" column of product feed connections |
| `751400112` | on | Creation / claim success screen |
| `3295749912` | on | Business search presentation |
| `872987069` | off (rule at 0%) | Extra parameter of the business discovery list |
| `3901769549` | off | **Start a chat with a business from its card in a ChatGPT answer** |
| `443727182` | on | Conversation starters of business agents |
| `4278154268` | on | Profile invitations |
| `800601524` | on | Hides profile views for ecommerce profiles |

Owner and admin accounts had the same values on every Business Hub gate. Flag names say what a flag is called, not exactly what it does.

## In the code, closed or unused for these accounts
- "Start a chat" with a business from its card (gate off).
- Product feeds (file upload, hosted URL, SFTP), Shopify connection, merchant agreement.
- Ad accounts linked to a profile, $500 ad credit after a claim.
- Agent suspension ("Campaigns using this agent can't deliver ads, and customers can't chat with it").
- Government ID verification before publishing, "Claim under review", "Dispute under review".
- OpenAI-internal read-only `admin-view`.

## In ChatGPT answers (same period, free account, France)
- Each turn carries a usage class `turn_use_case`: `instant search`, `local`, `search`, `shopping`, `text`, `thinking`, `connectors`.
- Since Nov 17, 2026 each turn carries an `ads` eligibility event. Ads Manager matches on country targeting and free-text "context hints", not on Business Hub topics.

## Asked for on OpenAI's forum
An API for Business Hub was requested [in November](https://community.openai.com/t/api-for-business-profile-insights/1420207) and [in December](https://community.openai.com/t/chatgpt-business-profile-api/1433622). OpenAI Support passed the request on, with no date. The help page says that an API and report export aren't currently supported.
