# Web search engines

The built-in model's web search (`host/maipai_packages/web_search/search.py`) asks one source per question: the Wikipedia API for plain facts, a Google or Bing News RSS feed for recent news, or a `ddgs` engine for everything else. `ddgs` is an optional extra (`web-search`) that runs on the host; Wikipedia and the feeds use stdlib `urllib` only. No extra server, no new dependency.

## Engines tested

ddgs 9.16.1 registers exactly these text engines (`from ddgs.engines import ENGINES`, key `text`): `brave`, `duckduckgo`, `grokipedia`, `mojeek`, `startpage`, `wikipedia`, `yahoo`.

Bing and Google are gone from the list because ddgs 9.16.1 does not register them. Passing either name makes ddgs warn "backends do not exist or are disabled" and silently switch to its `auto` mode, which is flaky (it failed after 3.1 s on 2026-12-07 and the robot answered with no results, `backend=none status=empty`). Revisit when a newer ddgs registers them. Yandex and Anna's Archive stay excluded.

Measured one engine at a time on the lab Mac, ddgs 9.16.1, 2026-12-07 evening, before the change:

| ddgs backend | Result | Time | Tier then (2026-12-07) |
|---|---|---|---|
| yahoo | 3 results | 2.2 s | 1 |
| brave | 3 results | 0.7 s | 1 |
| duckduckgo | "No results found" | | 2 |
| mojeek | "No results found" | | 3 |
| startpage | "No results found" | | 3 |
| grokipedia | plain facts only, not used | | none |
| wikipedia | fails every call (2026-12-08), not asked | | none (Wikipedia's own API is the last resort) |

Final live check after the change, one call per engine, same Mac, query "latest news about space telescopes" (Wikipedia: "Alan Turing"), 4 s timeout (3 s Wikipedia):

| ddgs backend | Result | Time |
|---|---|---|
| yahoo | "No results found" | 0.6 s |
| brave | 3 results | 0.7 s |
| duckduckgo | "No results found" | 0.1 s |
| mojeek | "No results found" | 0.3 s |
| startpage | "No results found" | 0.3 s |
| wikipedia | 1 result | 0.2 s |

Measured again on 2026-12-08 (the robot's spoken search failed on every engine, log: yahoo, brave and duckduckgo "gave nothing", `backend=none status=empty`), ddgs 9.16.1, same query repeated:

| ddgs backend | Result |
|---|---|
| yahoo | answers about 60 to 70 percent of calls, fails at random (ok, ok, FAIL, FAIL; ok, ok, FAIL, ok), 0.9 to 3 s |
| brave | fails every call within 0.1 s after a few calls (it answered once earlier: likely per-IP rate limiting) |
| duckduckgo, mojeek, startpage | always fail |
| wikipedia (ddgs backend) | fails every call, no longer asked |

Yahoo and Brave are flaky from this network, not dead, so one failure must not take an engine out of the rotation. The old policy (one failure blocks for 10 minutes) left nothing healthy after one random Yahoo failure.

The tiers are the owner's decision (2026-12-07), from his experience of which engines block least, then limited to the engines ddgs registers. An engine that fails repeatedly sits out (see The rule) and is then asked again, so a tier that works from another network recovers by itself.

Left out on purpose:

- Yandex: a Russian company, so the owner does not want spoken questions sent there (privacy).
- Anna's Archive: a shadow library, not a source of facts for spoken answers.
- Grokipedia: registered by ddgs but not a neutral fact source for spoken answers; not asked.

## Research (2026-12-08)

Sources: github.com/deedy5/ddgs README, releases, issues #497 and #498; our own measurements below.

- Every ddgs engine is scraped and its parsers are breaking. In ddgs 9.16.1 DuckDuckGo gets HTTP 202 (an anomaly page), Brave gets 429, and Mojeek, Startpage, Yahoo, Wikipedia and Grokipedia return 200 with zero parsed results (markup drift). The library reports a 403 or 429 as "No results found", so a block and an empty result look the same.
- Bing text search is not registered in ddgs (only BingImages and BingNews). The README documents no health API and no rules for its `auto` fan-out.
- Proxies, Tor and request jitter are overkill for one home IP at a few searches an hour. What helps: explicit engine names, a short timeout and a fresh `DDGS` instance per attempt.
- Our measurements: Yahoo about 65 percent success, Brave blocks after one or two calls, the ddgs `wikipedia` backend fails every call.
- Ideas (not dependencies) from c0decave/multi-websearch-mcp 0.3.0rc2: a second news source and a pause that doubles. Not taken: reciprocal-rank merging, paid tiers, a SearXNG server.

## The rule

One source answers each question. The order, from the cleaned query (`question_kind`):

1. **Plain fact** ("who is", "what is", "where is", "when was", offices, "release date of", "when does X come out"): the Wikipedia API first (`wikipedia` in the log), stdlib `urllib`, User-Agent `MaiPaiStackChan/1.0 (home robot; local)`, 3 s timeout. One request with `generator=search` and `prop=extracts` returns the top hits with intro extracts (shape checked live 2026-12-08: `query.pages.<id>` with `title`, `index`, `extract`). The question stem is dropped from the Wikipedia query ("who is Alan Turing" asks for "Alan Turing"). The two best hits go to the model as `<title> (en.wikipedia.org): <extract>`. Only when it finds nothing do the engines run.
2. **Recent news** (a news word wins over a fact word: "latest", "news", "score", "today", "who won", "price of"): Google News RSS (`news_google`, `https://news.google.com/rss/search?q=<query>&hl=en-US&gl=US&ceid=US:en`) and Bing News RSS (`news_bing`, `https://www.bing.com/news/search?q=<query>&format=rss`) take turns per question (round-robin, `_NEWS_NEXT`); a feed that gives nothing or errors hands over to the other, then the engines run. `urllib` and `xml.etree`, 3 s timeout, top 3 items as `<title> (<source>): <pubDate>`. Both feeds are keyless and unofficial, so any HTTP or parse error means "gave nothing". Shapes checked live 2026-12-08: Google puts the source in `<source>` and ends the title with " - <source>" (cut off); Bing puts it in `<News:Source>`, whose namespace URI contains the query, so the element is matched by its local name.
3. **Everything else, and whatever steps 1 and 2 could not answer**: a ddgs engine. Each attempt asks ONE named backend on a FRESH `DDGS` instance, never `auto`.
4. **Last resort**: for a news or general question that no engine answered, Wikipedia is asked once. A fact question already asked it, so it is not asked twice.

Engines:

- `TIERS = (("yahoo", "brave"), ("startpage",), ("duckduckgo",))`. Mojeek is gone (200 with zero results). The ddgs `wikipedia` backend is never asked.
- At the first search the package reads the registered names (`from ddgs.engines import ENGINES`, `ENGINES["text"]`) and drops any tier engine that is not registered, with one INFO line naming what was dropped. If that import changes or ddgs is missing, the tuple is used as is.
- A question goes to the next healthy engine of the first tier that has one; inside a tier the engines take turns (`_NEXT`), so Yahoo and Brave share the traffic. A lower tier is asked only while every engine above it is blocked or used up for this question.
- Up to 4 engine requests per spoken question inside one 7 s budget (4 s per engine). Fresh engines before repeats; an engine is asked at most twice per question and a repeat waits 0.4 s. The news feeds and Wikipedia are extra requests of 3 s at most each, so the worst case for a news question is two feeds, four engine requests and Wikipedia.
- Query cleaning: every source gets `clean_query(text)`, not the raw sentence. Leading and trailing filler ("hey", "ok", "can you", "please", "search the web and tell me", "look up", "tell me", "I want to know") is stripped; under 2 words left means the original is used. The cache key uses the cleaned query.

Pause policy (engines and both news feeds; Wikipedia is not paused, an empty answer there is normal for an unknown name):

- A failure counts: an error, a timeout, an empty feed, or a silent block (HTTP 200 with zero parsed results, which ddgs reports as "No results found").
- The 3rd failure in a row pauses the source 2 minutes. Each further failure of the same source doubles the pause: 2, 4, 8, 16 ... minutes, at most 6 hours. A success resets the count and the pause. Nothing is written to disk, so a restart starts clean.
- When every engine is paused, the engine pauses and counts are lifted, since a shared failure is likelier the network than the engines; the 2 minute backoff then covers it.
- Every source that gave nothing logs one INFO line, `web search source <wikipedia|news_google|news_bing|<engine>> gave nothing (<error class or EmptyResult>)`, with no query text. The final line `web search completed backend=<source> status=... query_len=<n>` names the source that answered and the length of the cleaned query.
- Every source failing sets the 2 minute backoff (no requests at all).
- Unchanged limits: 5 s cooldown, 30 per hour (one slot per question), 10 minute cache per question, child-profile block, tight triggers, the no-date guard (it applies to every source), built-in model only, default on.

## Privacy wording

One definition, translated in the shipped languages: "Sends what you ask to Wikipedia, Google News or Bing News, or a web search engine (Yahoo, Brave, Startpage or DuckDuckGo). Turn it off to keep everything in your home." It names every host a question can reach; Mojeek, Yandex and Anna's Archive are not named because they are not used.

## Not verified

- Each engine got one call, so nothing is known about how they behave under sustained use or from other networks. The two news feeds got one real call each (2026-12-08); Google and Bing may change or block these unofficial feeds without notice, which the pause policy absorbs.
- Source order, rotation, pauses and fall-through are tested with fake clients, a fake clock and fake fetches only (`host/tests/test_web_search.py`).
