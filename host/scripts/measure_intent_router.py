"""Measure the intent router against the labeled set (docs/design/intent-router.md).

    cd host && uv run python scripts/measure_intent_router.py --server <llama-server> --model <Q8_0.gguf> [--f16 <F16.gguf>]

Starts its own embedding servers on spare ports (never the chat model's port), tunes the threshold and margin on the "tune" half of
host/tests/fixtures/intent_utterances.json, reports accuracy on the "heldout" half only, then times single sentences and reads
the server's memory. Prints one JSON document (and a readable summary on stderr). Nothing is spoken; no robot is touched.
"""

from __future__ import annotations

import argparse
import itertools
import json
import statistics
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

HOST = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOST))

from maipai_bot_host.brain import intent_router as ir  # noqa: E402
from maipai_bot_host.brain import local_tools  # noqa: E402

FIXTURE = HOST / "tests" / "fixtures" / "intent_utterances.json"
LABELS = ir.INTENTS
NO_TOOL = {"chat", "command"}


def regex_intent(text: str) -> str:
    """What the regexes did before the router: the tool that would answer, else search, else the chat model."""
    from maipai_packages.web_search.search import should_search

    q = local_tools._query(text)
    if local_tools._CLOCK.search(q):
        return "clock"
    if local_tools._DATE.search(q):
        return "date"
    if local_tools._COUNTDOWN.search(q):
        return "countdown"
    if local_tools._PERCENT.search(q):
        return "math"
    c = local_tools._CONVERSION.search(q)
    if c and c[2] in local_tools._UNITS and c[3] in local_tools._UNITS and local_tools._UNITS[c[2]][1] == local_tools._UNITS[c[3]][1]:
        return "convert"
    if local_tools._MATH_WORD.search(q) or local_tools._MATH_OPS.search(q):
        return "math"  # the old code answers these with a canned "that did not work" when the sentence is not arithmetic
    return "search" if should_search(text) else "chat"


def metrics(rows: list[tuple[str, str, str]]) -> dict:
    """rows: (text, truth, predicted)."""
    n = len(rows)
    right = sum(t == p for _, t, p in rows)
    tool_right = sum((t in NO_TOOL and p in NO_TOOL) or t == p for _, t, p in rows)
    false_search = [x for x, t, p in rows if t in NO_TOOL and p == "search"]
    false_tool = [x for x, t, p in rows if t in NO_TOOL and p not in NO_TOOL]
    missed_search = [x for x, t, p in rows if t == "search" and p != "search"]
    confusion = {t: Counter(p for _, tt, p in rows if tt == t) for t in LABELS}
    per_class = {t: round(sum(1 for _, tt, p in rows if tt == t and p == t) / max(1, sum(1 for _, tt, _ in rows if tt == t)), 3) for t in LABELS}
    return {
        "n": n, "accuracy": round(right / n, 4), "tool_decision_accuracy": round(tool_right / n, 4),
        "false_searches_on_chat_or_command": false_search, "false_tools_on_chat_or_command": false_tool,
        "missed_searches": missed_search, "per_class_recall": per_class,
        "confusion": {t: dict(c) for t, c in confusion.items()},
    }


def start(server: Path, model: Path, *, cpu_only: bool) -> ir.EmbedServer:
    srv = ir.EmbedServer(server, model, cpu_only=cpu_only)
    srv.start()
    if not srv.wait_until_up(60):
        raise SystemExit(f"The embedding server did not start for {model}.")
    return srv


def batched(embed, texts: list[str], size: int = 64) -> list[list[float]]:
    out: list[list[float]] = []
    for i in range(0, len(texts), size):
        out.extend(embed(texts[i : i + size]))
    return out


def rss_mb(pid: int | None) -> float | None:
    if not pid:
        return None
    try:
        return round(int(subprocess.check_output(["ps", "-o", "rss=", "-p", str(pid)], text=True).strip()) / 1024, 1)
    except (OSError, ValueError, subprocess.CalledProcessError):
        return None


def timing(values: list[float]) -> dict:
    values = sorted(values)
    return {"median_ms": round(statistics.median(values), 2), "p90_ms": round(values[int(0.9 * (len(values) - 1))], 2), "n": len(values)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--f16")
    ap.add_argument("--out")
    args = ap.parse_args()
    items = json.loads(FIXTURE.read_text(encoding="utf-8"))["items"]
    tune = [r for r in items if r["split"] == "tune"]
    held = [r for r in items if r["split"] == "heldout"]
    examples = ir.load_examples()
    report: dict = {"labeled": {"total": len(items), "tune": len(tune), "heldout": len(held)}, "examples": {k: len(v) for k, v in examples.items()}}

    srv = start(Path(args.server), Path(args.model), cpu_only=False)
    try:
        flat = [s for name in examples for s in examples[name]]
        began = time.monotonic()
        ex_vectors = srv.embed(flat, 30.0)  # ALL examples in one batched call
        report["example_batch_seconds"] = round(time.monotonic() - began, 3)
        vectors, at = {}, 0
        for name in examples:
            vectors[name] = ex_vectors[at : at + len(examples[name])]
            at += len(examples[name])
        texts = [ir.normalize(r["text"]) for r in items]
        utt = dict(zip([r["text"] for r in items], batched(lambda t: srv.embed(t, 30.0), texts)))

        base = ir.IntentRouter(lambda t: [], examples, vectors=vectors)
        scored = {text: base.scores(v) for text, v in utt.items()}  # similarity to every intent, computed once per sentence

        def router(th, mg, se):
            return ir.IntentRouter(lambda t: [], examples, vectors=vectors, threshold=th, margin=mg, short_extra=se)

        def predict(rows, th, mg, se, mode):
            r = router(th, mg, se)
            out = []
            decide = lambda text: r.decide_scores(ir.normalize(text), scored[text]).intent
            for row in rows:
                text = row["text"]
                if mode == "router":
                    pred = decide(text)
                else:
                    forced = ir.keyword_intent(text)
                    if forced:
                        pred = forced
                    elif ir._WEATHER.search(text):
                        pred = "chat"
                    elif local_tools.fast_path_intent(text):
                        pred = local_tools.fast_path_intent(text)
                    else:
                        pred = decide(text)
                        if mode == "router+rules+regex_search" and pred == "chat" and len(text.split()) >= 3 and regex_intent(text) == "search":
                            pred = "search"
                out.append((text, row["label"], pred))
            return out

        # tune on the tune half: every setting within one point of the best tune accuracy is acceptable; of those take the one with the
        # fewest wrongly fired tools on chat and command rows (a false search sends a private sentence to the internet), then the
        # highest threshold and margin (the more cautious one)
        grid = []
        for th, mg, se in itertools.product([x / 100 for x in range(20, 82, 2)], [x / 100 for x in range(0, 16, 1)], [0.0, 0.05, 0.10, 0.15]):
            rows = predict(tune, th, mg, se, "router+rules")
            wrong_tools = sum(1 for _, t, p in rows if t in NO_TOOL and p not in NO_TOOL)
            grid.append((sum(t == p for _, t, p in rows) / len(rows), wrong_tools, th, mg, se))
        top = max(g[0] for g in grid)
        acc, _, th, mg, se = min((g for g in grid if g[0] >= top - 0.01), key=lambda g: (g[1], -g[2], -g[3], -g[4]))
        report["tuned"] = {"threshold": th, "margin": mg, "short_extra": se, "tune_accuracy": round(acc, 4), "best_tune_accuracy": round(top, 4),
                           "rule": "grid threshold 0.20-0.80, margin 0-0.15, short_extra 0-0.15; within 1 point of the best tune accuracy, fewest wrongly fired tools on chat/command, then highest threshold, margin and short-sentence extra"}
        report["tuned_heldout_accuracy"] = metrics(predict(held, th, mg, se, "router+rules"))["accuracy"]
        report["product_constants"] = {"threshold": ir.THRESHOLD, "margin": ir.MARGIN, "short_extra": ir.SHORT_EXTRA}
        th, mg, se = ir.THRESHOLD, ir.MARGIN, ir.SHORT_EXTRA  # report what the product ships with

        report["heldout"] = {
            "a_regexes": metrics([(r["text"], r["label"], regex_intent(r["text"])) for r in held]),
            "b_router_alone": metrics(predict(held, th, mg, se, "router")),
            "c_router_plus_rules": metrics(predict(held, th, mg, se, "router+rules")),
            "d_router_plus_rules_plus_regex_search": metrics(predict(held, th, mg, se, "router+rules+regex_search")),
        }
        report["tune_half"] = {
            "a_regexes": metrics([(r["text"], r["label"], regex_intent(r["text"])) for r in tune])["accuracy"],
            "c_router_plus_rules": metrics(predict(tune, th, mg, se, "router+rules"))["accuracy"],
            "d_router_plus_rules_plus_regex_search": metrics(predict(tune, th, mg, se, "router+rules+regex_search"))["accuracy"],
        }
        report["all_rows_c_errors"] = [(t, lab, p) for t, lab, p in predict(items, th, mg, se, "router+rules") if lab != p]

        # latency: one sentence at a time, three passes, on the GPU server
        sample = [r["text"] for r in held][:60]
        for text in sample[:5]:
            srv.embed([ir.normalize(text)], 5.0)  # warm
        embed_ms, route_ms = [], []
        r = router(th, mg, se)
        for _ in range(3):
            for text in sample:
                began = time.perf_counter()
                v = srv.embed([ir.normalize(text)], 5.0)[0]
                embed_ms.append((time.perf_counter() - began) * 1000)
                r.decide(ir.normalize(text), v)
                route_ms.append((time.perf_counter() - began) * 1000)
        report["latency_default_device"] = {"embed_call": timing(embed_ms), "embed_plus_decision": timing(route_ms)}
        report["memory_mb_default_device"] = rss_mb(srv.pid)
        devices = subprocess.run([args.server, "--list-devices"], capture_output=True, text=True).stdout
        report["devices"] = devices.strip()
        q8_vectors = {text: v for text, v in utt.items()}
    finally:
        srv.stop()

    cpu = start(Path(args.server), Path(args.model), cpu_only=True)
    try:
        sample = [r["text"] for r in held][:60]
        for text in sample[:5]:
            cpu.embed([ir.normalize(text)], 5.0)
        ms, total_ms = [], []
        for _ in range(3):
            for text in sample:
                began = time.perf_counter()
                v = cpu.embed([ir.normalize(text)], 5.0)[0]
                ms.append((time.perf_counter() - began) * 1000)
                r.decide(ir.normalize(text), v)
                total_ms.append((time.perf_counter() - began) * 1000)
        report["latency_cpu_only"] = {"embed_call": timing(ms), "embed_plus_decision": timing(total_ms)}
        report["memory_mb_cpu_only"] = rss_mb(cpu.pid)
    finally:
        cpu.stop()

    if args.f16:
        f16 = start(Path(args.server), Path(args.f16), cpu_only=False)
        try:
            vecs = batched(lambda t: f16.embed(t, 30.0), [ir.normalize(r["text"]) for r in items])
            cos = [ir.dot(a, b) for a, b in zip(vecs, (q8_vectors[r["text"]] for r in items))]
            report["q8_vs_f16_cosine"] = {"min": round(min(cos), 5), "mean": round(sum(cos) / len(cos), 5)}
        finally:
            f16.stop()

    text = json.dumps(report, indent=1, default=str)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
