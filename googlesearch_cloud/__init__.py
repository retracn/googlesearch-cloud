"""Drop-in replacement for googlesearch-python's search(): Google results that keep working.

googlesearch-python parses Google's basic (no-JavaScript) results page, which Google retired, so it now
returns nothing or hits 429 errors. This package keeps the same search() signature and SearchResult objects
and gets the results from a hosted Google search endpoint (an Apify Actor billed to your Apify account).

    from googlesearch_cloud import search          # instead of: from googlesearch import search
    for url in search("best crm for startups", num_results=20):
        print(url)
"""
import os
from concurrent.futures import ThreadPoolExecutor
from time import sleep

import requests

__all__ = ["search", "SearchResult", "ENDPOINT"]
__version__ = "0.1.0"

ENDPOINT = "https://automationnation--google-custom-search-api.apify.actor/customsearch/v1"
MIN_TIMEOUT = 60  # each request fetches live Google results, usually in 4-10 s


class SearchResult:
    def __init__(self, url, title, description):
        self.url = url
        self.title = title
        self.description = description

    def __repr__(self):
        return f"SearchResult(url={self.url}, title={self.title}, description={self.description})"


def _token(token):
    token = token or os.environ.get("APIFY_TOKEN")
    if not token:
        raise ValueError(
            "googlesearch-cloud needs an Apify API token: set the APIFY_TOKEN environment variable or pass token=... "
            "Get one free at https://console.apify.com/settings/integrations (searches cost $5 per 1,000 on your Apify account)."
        )
    return token


def _req(token, term, num, start, lang, safe, region, proxies, timeout, ssl_verify):
    params = {"q": term, "num": num, "start": start, "hl": lang}
    if region:
        params["gl"] = region
    if safe and str(safe).lower() not in ("off", "none", "false", "0"):
        params["safe"] = "active"
    resp = requests.get(
        ENDPOINT,
        params=params,
        headers={"Authorization": f"Bearer {token}"},
        proxies=proxies,
        timeout=max(timeout or 0, MIN_TIMEOUT),
        verify=True if ssl_verify is None else ssl_verify,
    )
    if resp.status_code >= 400:
        try:
            message = resp.json()["error"]["message"]
        except Exception:
            message = resp.text[:300]
        raise requests.HTTPError(f"{resp.status_code} error from the Google search endpoint: {message}", response=resp)
    return resp.json()


def search(term, num_results=10, lang="en", proxy=None, advanced=False, sleep_interval=0, timeout=5, safe="active",
           ssl_verify=None, region=None, start_num=0, unique=False, token=None):
    """Search Google. Same arguments and results as googlesearch-python's search(), plus token (or APIFY_TOKEN).

    Yields result URLs, or SearchResult(url, title, description) objects when advanced=True. Google returns at most
    100 results per search. timeout is raised to at least 60 seconds because each request fetches live results.
    """
    token = _token(token)
    proxies = {"https": proxy, "http": proxy} if proxy and (proxy.startswith("https") or proxy.startswith("http") or proxy.startswith("socks5")) else None
    first = max(0, int(start_num)) + 1  # the endpoint's start is 1-based
    fetch = lambda start, num: _req(token, term, num, start, lang, safe, region, proxies, timeout, ssl_verify)
    # The pages this search needs are fetched in parallel (a page takes several seconds), then yielded in order.
    plan = []
    for start in range(first, min(first + num_results, 101), 10):
        plan.append((start, min(10, first + num_results - start, 101 - start)))
    with ThreadPoolExecutor(max_workers=min(5, max(1, len(plan)))) as pool:
        pages = list(pool.map(lambda sn: fetch(*sn), plan))
    fetched = 0
    seen = set()
    start = None
    for data in pages:
        items = data.get("items") or []
        new = 0
        for item in items:
            link = item.get("link", "")
            if unique and link in seen:
                continue
            seen.add(link)
            fetched += 1
            new += 1
            yield SearchResult(link, item.get("title", ""), item.get("snippet", "")) if advanced else link
            if fetched >= num_results:
                return
        next_page = (data.get("queries") or {}).get("nextPage")
        if new == 0 or not next_page:
            return
        start = next_page[0].get("startIndex")
    # Only reached when unique=True skipped repeats: carry on page by page.
    while start and fetched < num_results and start <= 100:
        if sleep_interval:
            sleep(sleep_interval)
        data = fetch(start, min(10, num_results - fetched))
        items = data.get("items") or []
        new = 0
        for item in items:
            link = item.get("link", "")
            if unique and link in seen:
                continue
            seen.add(link)
            fetched += 1
            new += 1
            yield SearchResult(link, item.get("title", ""), item.get("snippet", "")) if advanced else link
            if fetched >= num_results:
                return
        next_page = (data.get("queries") or {}).get("nextPage")
        if new == 0 or not next_page:
            return
        start = next_page[0].get("startIndex")
