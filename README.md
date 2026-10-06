# googlesearch-cloud

**A drop-in replacement for [googlesearch-python](https://github.com/Nv7-GitHub/googlesearch)'s `search()` that returns Google results again.**

`from googlesearch import search` now returns an empty list, or raises `429 Too Many Requests`. The library parses Google's basic (no-JavaScript) results page, and Google no longer serves it ([issue #113](https://github.com/Nv7-GitHub/googlesearch/issues/113)). `googlesearch-cloud` keeps the same function, arguments and `SearchResult` objects, and gets the results from a hosted Google search endpoint, so your code only changes its import.

```python
# pip install googlesearch-cloud      (or: pip install git+https://github.com/retracn/googlesearch-cloud)
# export APIFY_TOKEN=your_apify_token
from googlesearch_cloud import search   # was: from googlesearch import search

for url in search("best crm for startups", num_results=20):
    print(url)

for r in search("how to learn rust", num_results=5, advanced=True):
    print(r.title, r.url, r.description)
```

Tested on 6 October 2026 from a cloud server. On the same machine googlesearch-python returned 0 results for both test queries, and googlesearch-cloud returned 12 each, in about 15 seconds.

## Same arguments

`search(term, num_results=10, lang="en", proxy=None, advanced=False, sleep_interval=0, timeout=5, safe="active", ssl_verify=None, region=None, start_num=0, unique=False)` works as before, plus an optional `token`.

- `lang` → Google's interface language, `region` → country (`gl`), `safe="active"` → SafeSearch on (pass `safe=None` to turn it off).
- `start_num` skips the first results; `unique=True` drops repeated links.
- `advanced=True` yields `SearchResult(url, title, description)` with the same attributes and `repr`.
- `timeout` is raised to at least 60 seconds, because each request fetches live Google results (usually 4–10 seconds per page of 10; pages are fetched in parallel).
- Google returns at most 100 results per search.

## What it costs

Each page of up to 10 results is one search on your Apify account: **$5 per 1,000 searches**, so a 20-result search costs $0.01. Searches that return nothing are free. A [free Apify account](https://console.apify.com/sign-up) includes $5 of credit a month, about 1,000 searches. Your token is in [Settings → API & Integrations](https://console.apify.com/settings/integrations).

## How it works

The package calls [Google Custom Search API Alternative](https://apify.com/automationnation/google-custom-search-api), an Apify Actor that fetches live Google results through Apify's Google SERP proxy and returns them in the Custom Search JSON API format. The same endpoint is a drop-in for Google's Custom Search JSON API, which Google is retiring on 1 January 2027.

More drop-ins for broken libraries: [pytrends-cloud](https://github.com/retracn/pytrends-cloud), [youtube-transcript-cloud](https://github.com/retracn/youtube-transcript-cloud), [jobspy-google](https://github.com/retracn/jobspy-google). Guide: [googlesearch-python returns empty results](https://retracn.github.io/automationnation-actors/guides/googlesearch-python-empty-results/).

MIT licensed. Not affiliated with googlesearch-python or Google.
