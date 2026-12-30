# 8. "Website access": an OAI-SearchBot visit

The owner's dashboard has a "Website access" card: "Whether ChatGPT has been able to read info from your website."

## API
- `GET /chat/frontend/v1/business-profiles/{id}/website-crawl` → `status` (`crawled`, `not_crawled`, `unavailable`, `no_website`), `reason` (`fetch_failed`, `robots_blocked`, `robots_unreachable`), `last_crawled_at`, `can_request_recrawl`, `next_allowed_at`.
- `POST …/website-crawl/recrawl` (body `{}`) → `outcome`: `requested`, `already_fresh`, `blocked` (`robots_blocked`, `policy_blocked`), `busy`, `cooldown`. One request per hour.
- Interface texts: `fetch_failed` = "The latest website fetch did not return content"; `robots_blocked` = "The website currently blocks our Search crawler in robots.txt"; the scope note says "A re-crawl also visits eligible linked pages."

## What happens on your server (one case)
jerome-salomon.bcsbl.fr, Nov 21, 2026:
- `website-crawl` answered `status: crawled`, `last_crawled_at: 2026-11-21T12:57:32Z`.
- Raw server logs between 12:50 and 13:05 UTC held exactly two requests, at **12:57:31**, user agent OAI-SearchBot (Chrome-like variant), IPs in OpenAI's published searchbot ranges: `GET /robots.txt`, then `GET /` (200).
- For weeks before, OAI-SearchBot had only fetched `robots.txt` on that site. The next day the homepage was in OpenAI's search index ("Crawled: today"); the other pages were not.
- No new check happened in the following three days: nothing points to a scheduled re-fetch.

So the check is an OAI-SearchBot fetch of `robots.txt` and the profile URL. It is **not** a DNS check.

## When it fails
On another site, the card stayed at `not_crawled` / `fetch_failed` and **no request reached the server** after either check (raw logs, all user agents). The site was otherwise fetched daily by OAI-SearchBot. Cause unknown: queue, upstream block, or a different URL key. Each website change also starts a new DNS challenge, so old TXT records pile up; that did not change the card.

## Check it on your site
1. Note the time of a "Check again" click (or read `last_crawled_at`).
2. Search your raw logs for OAI-SearchBot in that minute and check the IP against https://openai.com/searchbot.json.
3. A day later, check whether the URL is in OpenAI's index.
