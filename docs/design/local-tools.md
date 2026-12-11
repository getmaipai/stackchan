# Local tools and web search

The own-LLM brain has a small deterministic tool router. It answers local time,
date, day, countdown, arithmetic and common unit conversion questions before
calling the model. The arithmetic parser accepts numbers and a restricted set
of operators; it never evaluates Python expressions. Spoken answers use the
normal reply variant pools.

Web search is a separate optional package, off by default. A search sends the
spoken question text to one source: Wikipedia first for a plain fact, Google News or Bing News for recent news, then Yahoo or Brave, Startpage and DuckDuckGo. It never uses profile data or memory notes,
and it is blocked while a child profile is active. Settings must explain this
before the feature is enabled. Each attempt writes one host log line with only
its status, never the query or result text. The package allows one search every
five seconds and thirty per hour, with a four-second client timeout. It returns
up to three titles and snippets with their source sites to the model. Search
errors are spoken plainly and do not fall back to invented facts.
