# 2. Profiles and access

## Two kinds of profiles

| | Website profile | Local listing |
|---|---|---|
| What it is | Your website (`profile_type: ecommerce`) | A place in OpenAI's own local business directory (`profile_type: local_business`) |
| Identified by | Your hostname (`website_host_v2`) | The directory entry (`entity_lookup_id`, prefix `lbe1_`) |
| What it counts | Answers that reference your site | Times the place is shown (e.g. a "near me" answer) |
| `analytics_scope` | `non_local` | `local` |
| Metrics | 3 (one `unsupported`) | 7 |
| Breakdowns and filters | Refused (422) | Platform, surface, country |

They are **separate counters**. An online company can have thousands of mentions on its website profile and a handful on its local listing. For an online business, the website profile is the one that matters. A shop can have both.

## Finding a business
- `GET /business-profiles/search?query=…&limit=16&include_local=true` returns `local_results` (OpenAI's local directory: name, address, website, logo, `entity_lookup_id`) and `results` (profiles already created, by anyone).
- `POST /business-profiles/resolve` (provider `chatgpt-local-business-entity-lookup`) returns a listing's claim state: `claim_domain`, `eligible_verification_methods` (`phone`, `domain`, or none), `is_verified`, `is_claim_protected`, `ownership.available_action`, `dispute_business_profile_id`.
- Category list: 848 options (`category_options`).

## Proving ownership

### Website profile
1. DNS TXT record at `openai-business-profile.<your-domain>` (bare domain).
2. The challenge lasts 24 hours; the first check opens 2 minutes after creation; checks are limited (`checks_exhausted`).
3. After DNS, the profile is `creation_pending`: **no numbers yet**. The Insights page doesn't even call the stats endpoints.
4. Next step: the owner's government-issued ID ("Complete verification with a government-issued ID before publishing").

Changing the website of an existing profile starts a new flow (`content_update`) with three checks: `content_screening`, `persona_strong` (authority) and `domain`. Old TXT records can stay in your zone next to new ones.

### Local listing
1. Find it in the Business Hub search, then claim it by phone or DNS.
2. The DNS claim uses another record: `openai-business-claim.www.<your-domain>`.
3. Business verification has its own status: `not_started`, `in_progress`, `approved`, `declined`.

**Local listings show data before verification is done.** One kept its mentions and breakdowns with verification `declined`; another showed (empty) stats with `not_started`. Website profiles never showed a number before full creation.

The local claim had a waitlist (`waitlist/claim` → `on_waitlist` on Nov 12, 2026, `continue` on Nov 17).

## Roles
- **Owner** and **admin** saw identical insights and topics for the same profiles in the November comparison.
- Verification status and permission to verify are separate fields. An admin can see `website_domain_verified: false` or `can_verify: false` where the owner sees `true`, and can get a 404 on Website access.
- Feature flags are identical for both roles on every Business Hub gate: the difference is server-side.
- Adding a member requires an eligible ChatGPT account (`business_profile_members_ineligible_personal` otherwise; also `ineligible_workspace`, `invalid_email`, `last_effective_admin`, `member_limit`, `original_account_unavailable`).
- Admin access can disappear: an admin account later answered "Business Profile is unavailable or access has changed".

## After a claim
The success screen offers "Get $500 in advertising credit", "Advertise on ChatGPT" and "Upgrade to a ChatGPT Business plan".
