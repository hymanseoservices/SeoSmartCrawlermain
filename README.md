# SeoSmartCrawlermain
mydatabase

## Automated crawler

`crawl_config.json` starts with no category jobs. Add real category-listing URLs before scheduled scans; the demo `example.com` URL is intentionally not used. The default request delay is 0.15 seconds. Queue and scheduled crawls that cannot load every configured category are marked failed, and queue failures fail the workflow while the database is still saved.

Automated email extraction uses the same scanner, priority ordering, email filters, and per-site page limit as the manual Email Extraction page. The default limit is 25 pages per site; set `email_max_pages` in `crawl_config.json` to adjust it. A blocked (403/429), challenge, transient network, or 5xx site is retried once after a randomized 5–10 second pause; successful sites receive no extra retry delay. Permanent 401/404/410 responses are not retried, and challenge or access-denial responses are never bypassed with Playwright.

The Crawl Queue stores each job's request delay, Playwright fallback choice, maximum pages per website, and selected priority pages. `email_keep_tlds` and `email_skip_patterns` apply to automated extraction as they do to the manual page.

For Streamlit Community Cloud, add `GITHUB_TOKEN = "..."` once under **Manage app → Settings → Secrets**. The app reads this secret automatically after reruns; it is not stored in the repository or crawler database.

## Crawl queue history

Backlink queue jobs rescan already-known articles, matching the manual Backlink Finder's behavior. `queue_use_browser` enables the queue-only Playwright fallback after ordinary request failures; access-denial and challenge responses are not bypassed. `use_browser` continues to control scheduled jobs independently. The Crawl Queue shows a diagnostic note when articles are found but no backlinks are extracted. Each workflow dispatch tags its pending jobs with a batch ID, which can be selected in the Crawl Queue view to see that run separately. Completed and failed queue rows can be cleared there; this only removes queue history and keeps crawl results in the database.
