# 9. Crossing the numbers with your logs

Business Hub has no URL. Your logs do. `scripts/hub_logs.py` reads them and gives you the pages.

## Which logs
Use the logs of your CDN if you have one: your server never sees the requests answered by the CDN cache, bots included. With Oncrawl, use a log export, the API or the MCP server.

## Clicks and visits
- A visit from ChatGPT has `chatgpt.com` as referrer **or** `utm_source=chatgpt.com` in the URL. Check both: on one website, the referrer alone caught 21 visits out of 174.
- Compare with `website_click`, by UTC day. On one website, logs found 94% of the clicks over 28 days, with a daily correlation of 0.73.

## Find the pages
| Signal | What it tells you |
|---|---|
| Topic of the day | Which subject, so which section of the website |
| Visits from ChatGPT | The page was shown, and someone clicked |
| ChatGPT-User | ChatGPT opened the page to answer: a strong sign that it was used |
| OAI-SearchBot | The page is in ChatGPT's index, and how fresh its entry is |

The best candidates are the pages where the signals agree. A page without any ChatGPT-User hit can still be mentioned: most answers come from the index, without opening the page. So the number of bot hits doesn't measure the number of mentions.
