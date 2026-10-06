import pytest
import requests

import googlesearch_cloud as gs


class FakeResp:
    def __init__(self, status, payload):
        self.status_code = status
        self._payload = payload
        self.text = str(payload)

    def json(self):
        return self._payload


def page(start, num, more=True, prefix="https://example.com/"):
    items = [{"title": f"Title {start + i}", "link": f"{prefix}{start + i}", "snippet": f"Snippet {start + i}"} for i in range(num)]
    body = {"kind": "customsearch#search", "items": items, "queries": {"request": [{"startIndex": start}]}}
    if more:
        body["queries"]["nextPage"] = [{"startIndex": start + num}]
    return body


@pytest.fixture
def calls(monkeypatch):
    log = []

    def fake_get(url, params=None, headers=None, proxies=None, timeout=None, verify=None):
        log.append({"url": url, "params": dict(params), "headers": headers, "timeout": timeout, "proxies": proxies})
        return FakeResp(200, page(params["start"], params["num"]))

    monkeypatch.setattr(gs.requests, "get", fake_get)
    monkeypatch.setenv("APIFY_TOKEN", "test-token")
    return log


def test_plain_urls_and_paging(calls):
    urls = list(gs.search("best crm", num_results=15))
    assert urls == [f"https://example.com/{i}" for i in range(1, 16)]
    assert [(c["params"]["start"], c["params"]["num"]) for c in calls] == [(1, 10), (11, 5)]
    assert calls[0]["headers"]["Authorization"] == "Bearer test-token"
    assert calls[0]["timeout"] == 60  # raised from the default 5 s


def test_advanced_results_match_googlesearch_python(calls):
    r = next(gs.search("q", advanced=True))
    assert isinstance(r, gs.SearchResult)
    assert (r.url, r.title, r.description) == ("https://example.com/1", "Title 1", "Snippet 1")
    assert repr(r) == "SearchResult(url=https://example.com/1, title=Title 1, description=Snippet 1)"


def test_parameters_map_to_the_endpoint(calls):
    list(gs.search("q", num_results=3, lang="de", region="de", safe=None, start_num=20, proxy="http://proxy:8080"))
    p = calls[0]["params"]
    assert (p["hl"], p["gl"], p["start"], p["num"]) == ("de", "de", 21, 3)
    assert "safe" not in p
    assert calls[0]["proxies"] == {"https": "http://proxy:8080", "http": "http://proxy:8080"}
    list(gs.search("q", num_results=1))
    assert calls[-1]["params"]["safe"] == "active"


def test_stops_when_results_run_out(monkeypatch):
    monkeypatch.setenv("APIFY_TOKEN", "t")

    def fake_get(url, params=None, **kw):
        start = params["start"]
        if start == 1:
            return FakeResp(200, page(1, 10))
        if start == 11:
            return FakeResp(200, page(11, 4, more=False))
        return FakeResp(200, {"queries": {}})  # past the end: no items, as the endpoint answers

    monkeypatch.setattr(gs.requests, "get", fake_get)
    assert len(list(gs.search("q", num_results=50))) == 14


def test_pages_are_fetched_in_parallel_and_yielded_in_order(calls):
    urls = list(gs.search("q", num_results=35))
    assert urls == [f"https://example.com/{i}" for i in range(1, 36)]
    assert sorted((c["params"]["start"], c["params"]["num"]) for c in calls) == [(1, 10), (11, 10), (21, 10), (31, 5)]


def test_unique_skips_repeated_links(monkeypatch):
    monkeypatch.setenv("APIFY_TOKEN", "t")
    dup = {"items": [{"link": "https://a.com", "title": "A", "snippet": ""}] * 3, "queries": {}}
    monkeypatch.setattr(gs.requests, "get", lambda *a, **k: FakeResp(200, dup))
    assert list(gs.search("q", num_results=3, unique=True)) == ["https://a.com"]


def test_missing_token_and_api_errors(monkeypatch):
    monkeypatch.delenv("APIFY_TOKEN", raising=False)
    with pytest.raises(ValueError, match="APIFY_TOKEN"):
        list(gs.search("q"))
    monkeypatch.setenv("APIFY_TOKEN", "bad")
    monkeypatch.setattr(gs.requests, "get", lambda *a, **k: FakeResp(401, {"error": {"message": "Unauthorized"}}))
    with pytest.raises(requests.HTTPError, match="401 error from the Google search endpoint: Unauthorized"):
        list(gs.search("q"))
