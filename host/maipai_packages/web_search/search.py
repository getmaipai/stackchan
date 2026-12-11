"""Web search handler. Sources in order: Wikipedia API (plain facts), Google or Bing News RSS (recent news), then ddgs engines.
The ddgs dependency is imported only when a search engine is asked."""

from __future__ import annotations

import json
import logging
import re
import threading
import time
import xml.etree.ElementTree as ET
from collections import deque
from collections.abc import Callable
from urllib.parse import quote_plus, urlsplit
from urllib.request import Request, urlopen

from maipai_bot_host import reply_variants
LOG = logging.getLogger(__name__)
_LOCK = threading.Lock()
_SEARCHES: deque[float] = deque()
_LAST_SEARCH = float("-inf")
_CACHE: dict[str, tuple[float, list[str]]] = {}  # same question within 10 minutes: no new request
_CACHE_TTL_S = 600.0
_BLOCKED_UNTIL: dict[str, float] = {}  # a source (engine or news feed) that failed 3 times in a row is skipped for a while
_FAILS: dict[str, int] = {}  # consecutive failures per source; a success resets it, a single or second failure blocks nothing
_BLOCK_AFTER = 3
_BLOCK_S = 120.0  # the first block; each further failure after a block doubles it (2, 4, 8 ... minutes)
_MAX_BLOCK_S = 6 * 3600.0
_BACKOFF_UNTIL = float("-inf")  # every source failed: no requests at all for 2 minutes
_BACKOFF_S = 120.0

_EXPLICIT = re.compile(
    r"\b(?:search|look\s+(?:it\s+|that\s+|this\s+)?up|google|find\s+out|check\s+(?:the\s+)?(?:web|internet|online)|"
    r"on\s+the\s+(?:web|internet)|what(?:'s| is) the news|who won|latest|current price of)\b", re.I)
# A recent-fact word only counts inside a question ("what is the price today"), never in plain chat ("I am busy right now").
_RECENT = re.compile(r"\b(?:what|who|when|where|which|how\s+much|how\s+many)\b[^?!.]{0,80}\b(?:today|now|current|currently|score|price)\b|\blatest\b", re.I)
_ROLE = re.compile(
    r"\bwho\s+is\s+(?:the\s+)?(?:current\s+)?(?:president|prime\s+minister|king|queen|pope|"
    r"monarch|mayor|governor|chancellor|secretary\s+of\s+state|ceo(?:\s+of\s+[^?!.]+)?)\b", re.I
)
_CHANGING = re.compile(
    r"\b(?:is\s+[^?!.]{1,100}\s+still\b|when\s+is\s+the\s+next\b|"
    r"when\s+is\s+the\s+new\s+[^?!.]{1,100}\s+coming\s+out\b|"
    r"release\s+date\s+of\b|when\s+does\s+[^?!.]{1,100}\s+(?:come\s+out|premiere|release)\b|"
    r"is\s+there\s+a\s+new\b|\b(?:202[5-9]|20[3-9]\d)\b)", re.I
)
_WEATHER = re.compile(r"\bweather\b", re.I)
_LOCAL_TIME = re.compile(r"\b(?:what time is it|what's the time|what is the time|current time|tell me the time)\b", re.I)
_LOCAL_DATE = re.compile(r"\b(?:date is it|today'?s date|what date|what's the date|what day is it|what day today|what day of the week|what weekday|day is it)\b", re.I)
_LOCAL_MATH = re.compile(r"\b(?:calculate|what is|what's|equals)\b.*\d|\d\s*(?:[+*/%^()-]|minus|plus|times|divided)\s*\d", re.I)
_LOCAL_CONVERSION = re.compile(r"\b-?\d+(?:\.\d+)?\s+[a-z]+\s+in\s+[a-z]+\b", re.I)
_SOCIAL = re.compile(r"\bhow\s+(?:are\s+you|is\s+it\s+going|have\s+you\s+been)\b", re.I)


def should_search(text: str) -> bool:
    if _SOCIAL.search(text):
        return False
    if (_WEATHER.search(text) or _LOCAL_TIME.search(text) or _LOCAL_DATE.search(text)
            or _LOCAL_MATH.search(text) or _LOCAL_CONVERSION.search(text)):
        return False
    return bool(_EXPLICIT.search(text) or _RECENT.search(text) or _ROLE.search(text) or _CHANGING.search(text))


# Engines asked through the ddgs library, in tiers (owner decision 2026-12-08, from the research in
# docs/design/web-search-engines.md). A question goes to the next healthy engine of the FIRST tier that has one, round-robin
# inside the tier, so Yahoo and Brave share the traffic; a lower tier is asked only while every engine above it is blocked or
# used up for this question. Every ddgs engine is scraped and its parsers drift, so each attempt asks ONE named backend on a
# FRESH DDGS instance and never "auto". Only names the installed ddgs registers are ever passed (an unregistered name makes
# ddgs warn and switch to "auto"). Mojeek is left out (200 with zero parsed results), the ddgs "wikipedia" backend too (the
# Wikipedia API is asked directly), Yandex (privacy) and Anna's Archive (not a fact source) on purpose.
TIERS = (("yahoo", "brave"), ("startpage",), ("duckduckgo",))
ENGINES = tuple(engine for tier in TIERS for engine in tier)
_NEXT = [0] * len(TIERS)  # per tier, where the next pick starts; moves past every pick so no engine takes all the load
_ACTIVE: tuple[tuple[str, ...], ...] | None = None  # TIERS without the engines ddgs does not register, set at first use
_ATTEMPTS = 4  # engine requests per spoken question, never more
_TRIES_PER_ENGINE = 2
_RETRY_PAUSE_S = 0.4
_TOTAL_BUDGET_S = 7.0
_ENGINE_TIMEOUT_S = 4.0
_WIKI_TIMEOUT_S = 3.0
_WIKI_URL = ("https://en.wikipedia.org/w/api.php?action=query&generator=search&gsrsearch={q}&gsrlimit=3&prop=extracts"
             "&exintro=1&explaintext=1&exchars=500&format=json&utf8=1")
_AGENT = "MaiPaiStackChan/1.0 (home robot; local)"
_WIKI = "wikipedia"
_NEWS_TIMEOUT_S = 3.0
_NEWS_MAX_BYTES = 600_000
# Keyless, unofficial feeds: any HTTP or parse error means "gave nothing". Two feeds take turns per question.
_NEWS_FEEDS = (
    ("news_google", "https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"),
    ("news_bing", "https://www.bing.com/news/search?q={q}&format=rss"),
)
_NEWS_NEXT = [0]  # which feed the next question asks first

# What kind of question this is, from the cleaned query. News words win; then plain facts (Wikipedia); the rest go to the engines.
_NEWS = re.compile(r"\b(?:latest|news|scores?|today|who\s+won|(?:current\s+)?price\s+of|current\s+price)\b", re.I)
_FACT = re.compile(
    r"\b(?:who|what|where)\s+(?:is|are|was|were)\b|\bwhen\s+(?:was|were|did)\b|\brelease\s+date\b|"
    r"\bwhen\s+(?:(?:is|does|will)\s+)?[^?!.]{1,100}\s+(?:comes?\s+out|coming\s+out|premieres?|releases?|released)\b", re.I)
_FACT_STEM = re.compile(r"^(?:(?:who|what|where)\s+(?:is|are|was|were)|when\s+(?:is|does|will|was|did))\s+", re.I)

# Filler the engine should not see ("hey, can you search the web and tell me ... please"). Longest phrases first.
_FILLER = (r"search\s+the\s+web\s+and\s+tell\s+me|search\s+the\s+web\s+for|search\s+the\s+web|search\s+for|look\s+up|"
           r"i\s+want\s+to\s+know|can\s+you|could\s+you|would\s+you|tell\s+me|google|please|okay|hey|ok")
_PUNCT = r"[\s,.;:!?\-]"
_LEAD_FILLER = re.compile(rf"^{_PUNCT}*(?:(?:{_FILLER})\b{_PUNCT}*)+", re.I)
_TRAIL_FILLER = re.compile(rf"(?:^|{_PUNCT}+)(?:please|thanks|thank\s+you|okay|ok)\b{_PUNCT}*$", re.I)


def clean_query(text: str) -> str:
    """The sentence without leading or trailing filler, as the engine should see it; the original when under 2 words remain."""
    query = re.sub(r"\s+", " ", text).strip()
    query = _LEAD_FILLER.sub("", query)
    previous = None
    while previous != query:
        previous = query
        query = _TRAIL_FILLER.sub("", query)
    query = query.strip(" ,.;:!?-")
    return query if len(query.split()) >= 2 else text.strip()

def question_kind(query: str) -> str:
    """"news" (recent events, scores, prices), "fact" (who, what, where, release dates, offices) or "general"."""
    if _NEWS.search(query):
        return "news"
    if _FACT.search(query) or _ROLE.search(query):
        return "fact"
    return "general"


def _wiki_terms(query: str) -> str:
    """The query without its question stem ("who is Alan Turing" asks for "Alan Turing"); the query itself when under 2 words remain."""
    terms = _FACT_STEM.sub("", query).strip()
    return terms if len(terms.split()) >= 2 else query


def _registered_names() -> set[str] | None:
    """The text engines ddgs registers, or None when that cannot be read (library missing or changed): then TIERS is used as is."""
    try:
        from ddgs.engines import ENGINES as registered

        return {str(name) for name in registered["text"]}
    except Exception:
        return None


def _active_tiers() -> tuple[tuple[str, ...], ...]:
    """TIERS minus any engine ddgs does not register; the first call logs one INFO line naming what was dropped."""
    global _ACTIVE
    if _ACTIVE is None:
        names = _registered_names()
        if names is None:
            _ACTIVE = TIERS
        else:
            _ACTIVE = tuple(tuple(engine for engine in tier if engine in names) for tier in TIERS)
            dropped = [engine for engine in ENGINES if engine not in names]
            if dropped:
                LOG.info("web search engines dropped, not registered in ddgs: %s", ", ".join(dropped))
    return _ACTIVE


class WebSearch:
    def __init__(self, *, child_present: Callable[[], bool] = lambda: False,
                 client_factory: Callable[..., object] | None = None,
                 monotonic: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] | None = None,
                 wiki_fetch: Callable[[str, float], object] | None = None,
                 news_fetch: Callable[[str, float], str] | None = None):
        self._child_present = child_present
        self._client_factory = client_factory
        self._monotonic = monotonic
        self._sleep = sleep
        self._wiki_fetch = wiki_fetch
        self._news_fetch = news_fetch

    def handle(self, text: str, speaker: str | None = None, *, forced: bool = False):
        del speaker
        global _BACKOFF_UNTIL
        if not forced and not should_search(text):  # forced: the intent router already decided this sentence needs a search
            return None
        if self._child_present():
            return reply_variants.pick("web_search_child")
        now = self._monotonic()
        query = clean_query(text)
        key = re.sub(r"[^a-z0-9]+", " ", query.lower()).strip()
        with _LOCK:
            cached = _CACHE.get(key)
            if cached is not None and now - cached[0] < _CACHE_TTL_S:
                LOG.info("web search completed backend=cache status=results query_len=%d", len(query))
                if _lacks_the_date(text, cached[1]):
                    return reply_variants.pick("web_search_no_date")
                return {"tool_result": "\n".join(cached[1])}
            if now < _BACKOFF_UNTIL:
                return reply_variants.pick("web_search_cooldown")
        try:
            self._take_slot()
        except RuntimeError as error:
            if str(error) == "cooldown":
                return reply_variants.pick("web_search_cooldown")
            return reply_variants.pick("web_search_rate")
        try:
            results, answered, last_error = self._search(query)
            LOG.info("web search completed backend=%s status=%s query_len=%d", answered or "none",
                     "results" if results else "empty", len(query))
            if results:
                with _LOCK:
                    if len(_CACHE) >= 50:
                        _CACHE.pop(next(iter(_CACHE)))
                    _CACHE[key] = (self._monotonic(), results)
                if _lacks_the_date(text, results):
                    return reply_variants.pick("web_search_no_date")
                return {"tool_result": "\n".join(results)}
            _BACKOFF_UNTIL = self._monotonic() + _BACKOFF_S
            if last_error and "timeout" in type(last_error).__name__.lower():
                return reply_variants.pick("web_search_timeout")
            return reply_variants.pick("web_search_failed")
        except ModuleNotFoundError:
            return reply_variants.pick("web_search_missing")
        except Exception as error:
            LOG.info("web search completed backend=none status=%s query_len=%d",
                     "timeout" if "timeout" in type(error).__name__.lower() else "failed", len(query))
            if "timeout" in type(error).__name__.lower():
                return reply_variants.pick("web_search_timeout")
            return reply_variants.pick("web_search_failed")

    def _search(self, query: str) -> tuple[list[str], str | None, Exception | None]:
        """One source answers: Wikipedia first for a plain fact, a news feed first for recent news (the two feeds take turns per
        question), then up to 4 engine requests inside one 7 s budget (the next healthy engine of the first tier that has one,
        fresh engines before repeats, a repeat only after a 0.4 s pause and at most twice). When all of that gave nothing and
        Wikipedia was not asked yet, it is asked once. Returns (results, source that answered, last error)."""
        kind = question_kind(query)
        last_error: Exception | None = None
        if kind == "fact":
            results, error = self._ask_wikipedia(query)
            if results:
                return results, _WIKI, None
            last_error = error or last_error
        elif kind == "news":
            results, source, error = self._ask_news(query)
            if results:
                return results, source, None
            last_error = error or last_error
        results, engine, error = self._search_engines(query)
        if results:
            return results, engine, None
        last_error = error or last_error
        if kind != "fact":
            results, error = self._ask_wikipedia(query)
            if results:
                return results, _WIKI, None
            last_error = last_error or error
        return [], None, last_error

    def _search_engines(self, query: str) -> tuple[list[str], str | None, Exception | None]:
        started = self._monotonic()
        last_error: Exception | None = None
        tiers = _active_tiers()
        tries: dict[str, int] = {}
        for attempt in range(_ATTEMPTS):
            remaining = _TOTAL_BUDGET_S - (self._monotonic() - started)
            if attempt and remaining < 0.5:
                break
            engine = self._pick(tiers, tries)
            if engine is None:
                break
            if tries.get(engine):  # the same engine again: give it a moment first
                if remaining < _RETRY_PAUSE_S + 0.5:
                    break
                (self._sleep or time.sleep)(_RETRY_PAUSE_S)
                remaining = _TOTAL_BUDGET_S - (self._monotonic() - started)
            tries[engine] = tries.get(engine, 0) + 1
            results, error = self._ask(engine, query, min(_ENGINE_TIMEOUT_S, max(remaining, 1.0)))
            if results:
                return results, engine, None
            last_error = error or last_error
        now = self._monotonic()
        if all(now < _BLOCKED_UNTIL.get(engine, float("-inf")) for tier in tiers for engine in tier):
            with _LOCK:  # every engine is blocked, so the fault is likelier the network: the 2 minute backoff covers it
                for engine in ENGINES:
                    _BLOCKED_UNTIL.pop(engine, None)
                    _FAILS.pop(engine, None)
        return [], None, last_error

    def _pick(self, tiers: tuple[tuple[str, ...], ...] | None = None, tries: dict[str, int] | None = None) -> str | None:
        """The next healthy engine of the first tier that has one this question may still ask (fewer than 2 tries); fresh
        engines come before repeats and that tier's pointer moves past the pick. None when no engine is left."""
        tiers = _active_tiers() if tiers is None else tiers
        tries = tries or {}
        now = self._monotonic()
        with _LOCK:
            for index, tier in enumerate(tiers):
                for wanted in range(_TRIES_PER_ENGINE):
                    for step in range(len(tier)):
                        position = (_NEXT[index] + step) % len(tier)
                        engine = tier[position]
                        if now >= _BLOCKED_UNTIL.get(engine, float("-inf")) and tries.get(engine, 0) == wanted:
                            _NEXT[index] = (position + 1) % len(tier)
                            return engine
        return None

    def _ask(self, backend: str, query: str, timeout: float) -> tuple[list[str], Exception | None]:
        """One request to one ddgs backend on a fresh DDGS instance (a reused one carries the failed session along)."""
        error: Exception | None = None
        results: list[str] = []
        try:
            if self._client_factory is None:
                from ddgs import DDGS

                factory = DDGS
            else:
                factory = self._client_factory
            hits = factory(timeout=timeout).text(query, backend=backend, max_results=3)
            results = _format_hits(hits)[:3]
        except ModuleNotFoundError:
            raise
        except Exception as caught:
            error = caught
        self._record(backend, bool(results), error)
        return results, error

    def _record(self, source: str, ok: bool, error: Exception | None) -> None:
        """A success resets the count. The 3rd failure in a row pauses the source 2 minutes and every further failure doubles
        the pause (2, 4, 8 ... minutes, at most 6 hours). A silent block (a 200 with nothing parsed) counts as a failure."""
        with _LOCK:
            if ok:
                _FAILS.pop(source, None)
                _BLOCKED_UNTIL.pop(source, None)
                return
            fails = _FAILS.get(source, 0) + 1
            _FAILS[source] = fails
            LOG.info("web search source %s gave nothing (%s)", source, type(error).__name__ if error else "EmptyResult")
            if fails < _BLOCK_AFTER:
                return
            block = min(_BLOCK_S * 2 ** (fails - _BLOCK_AFTER), _MAX_BLOCK_S)
            _BLOCKED_UNTIL[source] = self._monotonic() + block
            LOG.info("web search source %s paused for %d s after %d failures in a row", source, int(block), fails)

    def _ask_news(self, query: str) -> tuple[list[str], str | None, Exception | None]:
        """Recent news: the feed whose turn it is, then the other one on nothing or an error. Returns (results, feed, last error)."""
        with _LOCK:
            first = _NEWS_NEXT[0] % len(_NEWS_FEEDS)
            _NEWS_NEXT[0] = (first + 1) % len(_NEWS_FEEDS)
        last_error: Exception | None = None
        for step in range(len(_NEWS_FEEDS)):
            source, url = _NEWS_FEEDS[(first + step) % len(_NEWS_FEEDS)]
            if self._monotonic() < _BLOCKED_UNTIL.get(source, float("-inf")):
                continue
            error: Exception | None = None
            results: list[str] = []
            try:
                body = (self._news_fetch or _text_fetch)(url.format(q=quote_plus(query)), _NEWS_TIMEOUT_S)
                results = _parse_news(body)
            except Exception as caught:
                error = caught
            self._record(source, bool(results), error)
            if results:
                return results, source, None
            last_error = error or last_error
        return [], None, last_error

    def _ask_wikipedia(self, query: str) -> tuple[list[str], Exception | None]:
        """Wikipedia's own API, one request, no extra dependency. Returns "<title> (en.wikipedia.org): <extract>"."""
        error: Exception | None = None
        results: list[str] = []
        try:
            fetch = self._wiki_fetch or _wiki_fetch
            data = fetch(_WIKI_URL.format(q=quote_plus(_wiki_terms(query))), _WIKI_TIMEOUT_S)
            pages = sorted(((data or {}).get("query") or {}).get("pages", {}).values(), key=lambda page: page.get("index", 99))
            for page in pages[:2]:
                title, extract = _clean(page.get("title", "")), _clean(page.get("extract", ""))
                if title and extract:
                    results.append(f"{title} (en.wikipedia.org): {extract}")
        except Exception as caught:
            error = caught
        if not results:
            LOG.info("web search source %s gave nothing (%s)", _WIKI, type(error).__name__ if error else "EmptyResult")
        return results, error

    def _take_slot(self) -> None:
        global _LAST_SEARCH
        now = self._monotonic()
        with _LOCK:
            while _SEARCHES and now - _SEARCHES[0] >= 3600:
                _SEARCHES.popleft()
            if now - _LAST_SEARCH < 5:
                raise RuntimeError("cooldown")
            if len(_SEARCHES) >= 30:
                raise RuntimeError("hourly limit")
            _LAST_SEARCH = now
            _SEARCHES.append(now)


_ASKS_WHEN = re.compile(r"\b(?:when|release\s+date|come[s]?\s+out|coming\s+out|premiere[s]?)\b", re.I)
_MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_FULL_DATE = re.compile(rf"\b{_MONTH}\.?\s+\d{{1,2}}\b|\b\d{{1,2}}\s+{_MONTH}\b|\b\d{{4}}-\d{{2}}-\d{{2}}\b", re.I)


def _lacks_the_date(question: str, results: list[str]) -> bool:
    """A 'when' question whose results name no day and month: the small model would invent one (it did, 2026-12-07)."""
    return bool(_ASKS_WHEN.search(question)) and not _FULL_DATE.search(" ".join(results))


def _wiki_fetch(url: str, timeout: float) -> object:
    request = Request(url, headers={"User-Agent": _AGENT, "Accept": "application/json"})
    with urlopen(request, timeout=timeout) as response:  # noqa: S310 (fixed https URL)
        return json.loads(response.read().decode("utf-8"))


def _text_fetch(url: str, timeout: float) -> str:
    request = Request(url, headers={"User-Agent": _AGENT, "Accept": "application/rss+xml, application/xml"})
    with urlopen(request, timeout=timeout) as response:  # noqa: S310 (fixed https URL)
        return response.read(_NEWS_MAX_BYTES).decode("utf-8", errors="replace")


def _local(tag: object) -> str:
    return str(tag).rsplit("}", 1)[-1]


def _parse_news(body: str) -> list[str]:
    """Top 3 RSS items as "<title> (<source>): <pubDate>". Google ends its titles with " - <source>" (cut off here); Bing
    names the source in a News:Source element. Raises on malformed XML; an item without title or source is skipped."""
    results = []
    for item in ET.fromstring(body).iter("item"):
        fields = {_local(child.tag): _clean(child.text or "") for child in item}
        title, source, date = fields.get("title", ""), fields.get("Source") or fields.get("source", ""), fields.get("pubDate", "")
        if source and title.endswith(f" - {source}"):
            title = title[: -len(source) - 3].strip()
        if title and source:
            results.append(f"{title} ({source}): {date}" if date else f"{title} ({source})")
        if len(results) == 3:
            break
    return results


def _clean(value: object) -> str:
    return re.sub(r"\s+", " ", str(value)).strip()[:500]


def _format_hits(hits: object) -> list[str]:
    results = []
    for hit in list(hits or [])[:3]:
        title = _clean(hit.get("title", ""))
        body = _clean(hit.get("body", hit.get("snippet", hit.get("content", ""))))
        site = _site(str(hit.get("href", hit.get("url", ""))))
        if title and body and site:
            results.append(f"{title} ({site}): {body}")
    return results


def _site(url: str) -> str:
    try:
        host = urlsplit(url).hostname or ""
        return host.removeprefix("www.") if host else ""
    except ValueError:
        return ""
