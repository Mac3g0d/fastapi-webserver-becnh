#!/usr/bin/env python3
"""Aggregate results/raw/*/ into results/summary.csv, results/RESULTS.md and results/charts/*.png.

Usage: python bench/report.py [--raw results/raw] [--out results]

achieved_rps = completed requests (k6 http_reqs) / configured arrival duration (so slow-tail requests
that finish within k6's graceful stop still count, but the denominator is the offered-load window).
success_rps  = achieved_rps * (1 - error_rate); error_rate = k6 http_req_failed rate (non-200 or timeout/reset).
Latencies are k6 http_req_duration in ms over all completed requests (including failed ones).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENDPOINT_PATH = {"ok": "/ok", "sleep_250": "/sleep/250", "sleep_1000": "/sleep/1000"}
ENDPOINT_ORDER = list(ENDPOINT_PATH)
SCENARIO_ORDER = ["sequential", "mixed"]
FIELDS = ["config", "server", "interface", "loop", "scenario", "endpoint", "target_rps", "achieved_rps",
          "success_rps", "error_rate", "dropped_iterations", "p50", "p90", "p99", "max", "avg_cpu", "k6_avg_cpu", "max_rss_mb"]
FAMILY_COLOURS = {"granian": "#2a9d8f", "uvicorn": "#e76f51", "gunicorn": "#457b9d", "hypercorn": "#8d6bb5"}
DEFAULT_COLOUR = "#8a8a8a"


def dur_s(d: str) -> float:
    d = str(d).strip()
    for suf, m in (("ms", 0.001), ("s", 1), ("m", 60), ("h", 3600)):
        if d.endswith(suf):
            return float(d[: -len(suf)]) * m
    return float(d)


def load_json(p: Path):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def collect(raw: Path):
    rows, failures = [], []
    for d in sorted(p for p in raw.iterdir() if p.is_dir()):
        meta = load_json(d / "meta.json")
        if not meta:
            continue
        cfg = meta["config"]
        if meta.get("status") == "failed":
            failures.append((cfg["name"], meta.get("error", "?")))
        secs = dur_s(meta.get("params", {}).get("duration", "30s"))
        files = []
        for slug in ENDPOINT_ORDER:
            files.append(("sequential", f"sequential_{slug}", slug))
        files.append(("mixed", "mixed", None))
        for scenario, stem, only in files:
            data = load_json(d / f"{stem}.json")
            if not data:
                continue
            res = load_json(d / f"{stem}_resources.json") or {}
            target = meta.get("runs", {}).get(stem, {}).get("target_rps")
            for slug, e in data["endpoints"].items():
                if only and slug != only:
                    continue
                dur = e["http_req_duration"]
                ach = e["http_reqs"] / secs
                err = e["http_req_failed_rate"] or 0.0
                rows.append({
                    "config": cfg["name"], "server": cfg.get("server", ""), "interface": cfg.get("interface", ""),
                    "loop": cfg.get("loop", ""), "scenario": scenario, "endpoint": slug,
                    "target_rps": target, "achieved_rps": round(ach, 1), "success_rps": round(ach * (1 - err), 1),
                    "error_rate": round(err, 5), "dropped_iterations": e["dropped_iterations"],
                    "p50": rnd(dur.get("med")), "p90": rnd(dur.get("p90")), "p99": rnd(dur.get("p99")),
                    "max": rnd(dur.get("max")), "avg_cpu": rnd(res.get("avg_cpu_percent"), 1),
                    "max_rss_mb": rnd(res.get("max_rss_mb"), 1),
                    "k6_avg_cpu": rnd(res.get("k6_avg_cpu_percent"), 1),
                })
    return rows, failures


def rnd(v, n=2):
    return None if v is None else round(v, n)


def groups(rows):
    keys = sorted({(r["scenario"], r["endpoint"]) for r in rows},
                  key=lambda k: (SCENARIO_ORDER.index(k[0]), ENDPOINT_ORDER.index(k[1])))
    for k in keys:
        sel = sorted((r for r in rows if (r["scenario"], r["endpoint"]) == k),
                     key=lambda r: (-r["success_rps"], r["p99"] if r["p99"] is not None else 1e18))
        yield k, sel


def fmt(v, n=1):
    return "-" if v is None else f"{v:,.{n}f}"


def write_md(rows, failures, path: Path, raw: Path):
    out = ["# Benchmark results", "",
           "Server pinned to CPUs 0,1; k6 on CPUs 2,3. Sorted by success RPS (descending). "
           "Latencies in ms (k6 `http_req_duration`). CPU% is summed over the server process tree "
           "(100% = one core, max 200%); k6 CPU% likewise (k6 pinned to 2 cores, so values near 200% mean the load generator is saturated).", "",
           "- **achieved RPS**: completed requests / offered-load window; **success RPS**: excluding failed "
           "(non-200 / timeout / reset); **dropped**: k6 iterations that could not start (arrival rate not met, "
           "usually server saturation or VU cap).", ""]
    meta = next((load_json(p / "meta.json") for p in sorted(raw.iterdir()) if (p / "meta.json").exists()), None)
    if meta:
        v = meta.get("versions", {})
        out.append("Environment: " + ", ".join(f"{k} {v[k]}" for k in
                   ("python", "fastapi", "uvicorn", "granian", "gunicorn", "uvloop", "k6") if k in v) + "  ")
        lim = meta.get("limits", {})
        out.append(f"Limits: nofile={lim.get('nofile_soft')}, somaxconn={lim.get('somaxconn')}, "
                   f"ports={lim.get('ip_local_port_range')}")
        out.append("")
    for (scenario, ep), sel in groups(rows):
        out += [f"## {scenario} - {ENDPOINT_PATH[ep]}", "",
                "| # | config | server | iface | loop | target | achieved | success | err % | dropped | "
                "p50 | p90 | p99 | max | avg CPU % | k6 CPU % | max RSS MB |",
                "|--:|---|---|---|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|"]
        for i, r in enumerate(sel, 1):
            out.append(f"| {i} | {r['config']} | {r['server']} | {r['interface']} | {r['loop']} | "
                       f"{fmt(r['target_rps'], 0)} | {fmt(r['achieved_rps'], 0)} | {fmt(r['success_rps'], 0)} | "
                       f"{r['error_rate'] * 100:.2f} | {r['dropped_iterations']:,} | {fmt(r['p50'])} | "
                       f"{fmt(r['p90'])} | {fmt(r['p99'])} | {fmt(r['max'])} | {fmt(r['avg_cpu'], 0)} | {fmt(r['k6_avg_cpu'], 0)} | "
                       f"{fmt(r['max_rss_mb'], 0)} |")
        out.append("")
    if failures:
        out += ["## Failed configs", ""] + [f"- `{n}`: {e}" for n, e in failures] + [""]
    path.write_text("\n".join(out))


def charts(rows, outdir: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch

    outdir.mkdir(parents=True, exist_ok=True)
    for (scenario, ep), sel in groups(rows):
        for metric, title, log in (("success_rps", "Successful requests/s (higher is better)", False),
                                   ("p99", "p99 latency, ms (lower is better; log scale)", True)):
            data = [r for r in sel if r[metric] is not None]
            if not data:
                continue
            data.sort(key=lambda r: r[metric], reverse=(metric == "success_rps"))
            labels = [r["config"] for r in data]
            vals = [r[metric] for r in data]
            cols = [FAMILY_COLOURS.get(r["server"], DEFAULT_COLOUR) for r in data]
            fig, ax = plt.subplots(figsize=(10, max(3, 0.34 * len(data) + 1.6)))
            y = range(len(data))
            ax.barh(list(y), vals, color=cols)
            ax.set_yticks(list(y))
            ax.set_yticklabels(labels, fontsize=8)
            ax.invert_yaxis()
            if log:
                ax.set_xscale("log")
            for yi, v in zip(y, vals):
                ax.text(v, yi, f" {v:,.0f}" if v >= 100 else f" {v:,.1f}", va="center", fontsize=7)
            ax.set_xlim(right=max(vals) * (2.2 if log else 1.15))
            ax.set_title(f"{scenario} {ENDPOINT_PATH[ep]}: {title}", fontsize=10)
            ax.spines[["top", "right"]].set_visible(False)
            ax.grid(axis="x", alpha=0.3)
            fams = sorted({r["server"] for r in data})
            ax.legend(handles=[Patch(color=FAMILY_COLOURS.get(f, DEFAULT_COLOUR), label=f) for f in fams],
                      fontsize=8, loc="lower right", frameon=False)
            fig.tight_layout()
            fig.savefig(outdir / f"{scenario}_{ep}_{'rps' if metric == 'success_rps' else 'p99'}.png", dpi=130)
            plt.close(fig)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=str(ROOT / "results" / "raw"))
    ap.add_argument("--out", default=str(ROOT / "results"))
    a = ap.parse_args()
    raw, out = Path(a.raw), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows, failures = collect(raw)
    if not rows:
        print("no results found in", raw, file=sys.stderr)
    rows.sort(key=lambda r: (SCENARIO_ORDER.index(r["scenario"]), ENDPOINT_ORDER.index(r["endpoint"]),
                             -r["success_rps"]))
    with open(out / "summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(rows)
    write_md(rows, failures, out / "RESULTS.md", raw)
    if rows:
        charts(rows, out / "charts")
    print(f"wrote {len(rows)} rows -> {out}/summary.csv, RESULTS.md, charts/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
