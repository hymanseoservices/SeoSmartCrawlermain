# SeoSmartCrawlermain
mydatabase

## Automated crawler

`crawl_config.json` starts with no category jobs. Add real category-listing URLs before scheduled scans; the demo `example.com` URL is intentionally not used. Queue and scheduled crawls that cannot load every configured category are marked failed, and queue failures fail the workflow while the database is still saved.
