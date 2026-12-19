# SeoSmartCrawlermain
mydatabase

## Automated crawler

`crawl_config.json` starts with no category jobs. Add real category-listing URLs before scheduled scans; the demo `example.com` URL is intentionally not used. Queue and scheduled crawls that cannot load every configured category are marked failed, and queue failures fail the workflow while the database is still saved.

## Crawl queue history

Backlink queue jobs rescan already-known articles, matching the manual Backlink Finder's behavior. `queue_use_browser` enables the queue-only Playwright fallback for sites that challenge the Actions HTTP client; `use_browser` continues to control scheduled jobs independently. The Crawl Queue shows a diagnostic note when articles are found but no backlinks are extracted. Each workflow dispatch tags its pending jobs with a batch ID, which can be selected in the Crawl Queue view to see that run separately. Completed and failed queue rows can be cleared there; this only removes queue history and keeps crawl results in the database.
