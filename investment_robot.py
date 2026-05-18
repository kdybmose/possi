#!/usr/bin/env python3
"""
Nightly investment opportunity crawler.

Workflow:
1) Crawl configured RSS feeds and price snapshots.
2) Score potential opportunities.
3) Verify each candidate with at least two independent signals.
4) Persist a morning report that can be sent at 09:00.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import json
import math
import os
from pathlib import Path
from typing import Iterable

import feedparser
import requests
import yfinance as yf

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
REPORT_DIR = BASE_DIR / "reports"
CONFIG_PATH = BASE_DIR / "robot_config.json"


@dataclasses.dataclass
class Candidate:
    ticker: str
    reason: str
    source: str
    score: float


@dataclasses.dataclass
class VerifiedOpportunity:
    ticker: str
    thesis: str
    confidence: str
    checks: list[str]
    latest_price: float
    day_change_pct: float


NEWS_FEEDS = [
    "https://feeds.finance.yahoo.com/rss/2.0/headline?s=AAPL,MSFT,NVDA,GOOGL,AMZN,TSLA,META&region=US&lang=en-US",
    "https://www.marketwatch.com/rss/topstories",
    "https://www.investing.com/rss/news.rss",
]

KEYWORDS = {
    "buyback": 1.8,
    "guidance raised": 2.1,
    "beats": 1.4,
    "approval": 1.8,
    "contract": 1.3,
    "upgrade": 1.4,
    "record revenue": 1.9,
    "turnaround": 1.2,
    "margin expansion": 1.8,
}

DEFAULT_CONFIG = {
    "watchlist": ["AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "TSLA", "LLY", "JPM"],
    "min_score": 2.0,
    "min_avg_volume": 1_000_000,
    "timezone": "Europe/Copenhagen",
    "report_time": "09:00",
}


def ensure_dirs() -> None:
    DATA_DIR.mkdir(exist_ok=True)
    REPORT_DIR.mkdir(exist_ok=True)


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        CONFIG_PATH.write_text(json.dumps(DEFAULT_CONFIG, indent=2), encoding="utf-8")
        return DEFAULT_CONFIG
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def extract_candidates(watchlist: Iterable[str], min_score: float) -> list[Candidate]:
    found: list[Candidate] = []

    for feed in NEWS_FEEDS:
        parsed = feedparser.parse(feed)
        for entry in parsed.entries:
            title = (entry.get("title") or "").lower()
            summary = (entry.get("summary") or "").lower()
            text = f"{title} {summary}"
            for ticker in watchlist:
                if ticker.lower() not in text:
                    continue
                score = 0.0
                hits = []
                for kw, weight in KEYWORDS.items():
                    if kw in text:
                        score += weight
                        hits.append(kw)
                if score >= min_score:
                    found.append(
                        Candidate(
                            ticker=ticker,
                            reason=f"Keyword hits: {', '.join(hits)}",
                            source=feed,
                            score=round(score, 2),
                        )
                    )
    # deduplicate by best score per ticker
    best: dict[str, Candidate] = {}
    for c in found:
        if c.ticker not in best or c.score > best[c.ticker].score:
            best[c.ticker] = c
    return sorted(best.values(), key=lambda x: x.score, reverse=True)


def verify_candidate(candidate: Candidate, min_avg_volume: int) -> VerifiedOpportunity | None:
    ticker = yf.Ticker(candidate.ticker)
    hist = ticker.history(period="3mo", interval="1d")
    if hist.empty:
        return None

    latest = hist.iloc[-1]
    prev = hist.iloc[-2] if len(hist) > 1 else latest

    avg_volume = float(hist["Volume"].tail(20).mean())
    day_change = ((float(latest["Close"]) - float(prev["Close"])) / max(float(prev["Close"]), 1e-6)) * 100

    checks: list[str] = []

    # Check 1: liquidity
    if avg_volume >= min_avg_volume:
        checks.append(f"Likviditet ok (20d gennemsnitlig volumen: {avg_volume:,.0f})")

    # Check 2: trend confirmation
    sma20 = float(hist["Close"].tail(20).mean())
    sma50 = float(hist["Close"].tail(min(50, len(hist))).mean())
    if sma20 > sma50:
        checks.append("Kort trend over lang trend (SMA20 > SMA50)")

    # Check 3: momentum confirmation
    if day_change > 1.0:
        checks.append(f"Positiv dagsmomentum ({day_change:.2f}%)")

    # Rule: need at least 2 independent checks
    if len(checks) < 2:
        return None

    confidence = "Høj" if len(checks) >= 3 else "Mellem"
    thesis = f"{candidate.reason}. Verificeret med {len(checks)} uafhængige signaler."
    return VerifiedOpportunity(
        ticker=candidate.ticker,
        thesis=thesis,
        confidence=confidence,
        checks=checks,
        latest_price=round(float(latest["Close"]), 2),
        day_change_pct=round(day_change, 2),
    )


def build_report(opportunities: list[VerifiedOpportunity], run_time: dt.datetime) -> str:
    lines = [
        f"# Morgenrapport – {run_time.date().isoformat()}",
        "",
        "Denne rapport indeholder kun muligheder med mindst 2 verifikationer.",
        "",
    ]

    if not opportunities:
        lines.append("Ingen muligheder bestod verifikationen i nat.")
        return "\n".join(lines)

    for i, opp in enumerate(opportunities, start=1):
        lines.extend(
            [
                f"## {i}. {opp.ticker} ({opp.confidence} tillid)",
                f"- Seneste pris: ${opp.latest_price}",
                f"- Dagsændring: {opp.day_change_pct}%",
                f"- Tese: {opp.thesis}",
                "- Verifikation:",
                *[f"  - {check}" for check in opp.checks],
                "",
            ]
        )

    lines.append("\n> Dette er ikke finansiel rådgivning.")
    return "\n".join(lines)


def run() -> None:
    ensure_dirs()
    config = load_config()

    now = dt.datetime.utcnow().replace(microsecond=0)
    candidates = extract_candidates(config["watchlist"], config["min_score"])

    verified: list[VerifiedOpportunity] = []
    for candidate in candidates:
        verified_item = verify_candidate(candidate, config["min_avg_volume"])
        if verified_item:
            verified.append(verified_item)

    report_text = build_report(verified, run_time=now)

    stamp = now.strftime("%Y%m%d_%H%M%S")
    report_path = REPORT_DIR / f"morning_report_{stamp}.md"
    report_path.write_text(report_text, encoding="utf-8")

    log_path = DATA_DIR / "last_run.json"
    log_path.write_text(
        json.dumps(
            {
                "ran_at_utc": now.isoformat(),
                "candidate_count": len(candidates),
                "verified_count": len(verified),
                "report_path": str(report_path),
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"Saved report to: {report_path}")


if __name__ == "__main__":
    run()
