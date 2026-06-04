#!/usr/bin/env python3
"""
Rank SaaS listings by solo-founder attractiveness.

This script uses local listings already stored in SQLite and applies a
pragmatic heuristic:
1. Is the market validated?
2. Does the business look economically healthy?
3. Is the product scope plausible for one strong founder?
4. Are there obvious complexity or crowding penalties?
"""

from __future__ import annotations

import argparse
import csv
import math
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class Listing:
    id: int
    name: str
    asking_price: float | None
    ttm_revenue: float | None
    ttm_profit: float | None
    profit_margin: float | None
    multiple: float | None
    business_type: str | None
    url: str
    scraped_at: str | None


@dataclass(frozen=True)
class Rule:
    pattern: str
    points: float
    label: str


POSITIVE_RULES = [
    Rule(r"\bwordpress\b", 10, "wordpress distribution"),
    Rule(r"\bplugin(s)?\b", 12, "plugin footprint"),
    Rule(r"\bchrome extension\b", 10, "extension footprint"),
    Rule(r"\bfigma\b", 7, "design tooling"),
    Rule(r"\btailwind\b", 7, "developer tooling"),
    Rule(r"\bseo\b", 8, "clear acquisition use case"),
    Rule(r"\baffiliate\b", 8, "niche b2b motion"),
    Rule(r"\bcompetitor monitoring\b", 10, "clear competitive workflow"),
    Rule(r"\bad creative\b", 6, "specific marketing workflow"),
    Rule(r"\bworkflow(s)?\b", 7, "process automation"),
    Rule(r"\bn8n\b", 10, "automation niche"),
    Rule(r"\bcode review(s)?\b", 10, "developer painkiller"),
    Rule(r"\bengineering intelligence\b", 6, "engineering niche"),
    Rule(r"\bpricing intelligence\b", 8, "tight value proposition"),
    Rule(r"\bproject management\b", 6, "familiar recurring workflow"),
    Rule(r"\bemail\b", 4, "repeat usage"),
    Rule(r"\bautomation\b", 8, "labor-saving angle"),
    Rule(r"\blead generation\b", 6, "clear roi"),
    Rule(r"\bmonitoring\b", 7, "continuous need"),
    Rule(r"\bself-hosted\b", 8, "technical niche"),
    Rule(r"\bwhatsapp\b", 5, "narrow communication wedge"),
]

NEGATIVE_RULES = [
    Rule(r"\benterprise\b", -18, "enterprise sales burden"),
    Rule(r"\bhardware\b", -25, "hardware ops"),
    Rule(r"\biot\b", -16, "device complexity"),
    Rule(r"\bcrypto\b", -25, "regulatory and trust burden"),
    Rule(r"\bexchange\b", -20, "financial and compliance burden"),
    Rule(r"\bfintech\b", -16, "regulated surface area"),
    Rule(r"\btrading\b", -16, "sensitive use case"),
    Rule(r"\bsolana\b", -18, "crypto dependency"),
    Rule(r"\btoken\b", -18, "crypto dependency"),
    Rule(r"\bmarketplace\b", -18, "two-sided motion"),
    Rule(r"\bcommunity\b", -10, "community moderation burden"),
    Rule(r"\bnetwork\b", -10, "network effects dependency"),
    Rule(r"\bsocial media\b", -14, "crowded and channel-dependent"),
    Rule(r"\bcreator(s)?\b", -8, "volatile creator audience"),
    Rule(r"\bvideo\b", -12, "heavy media competition"),
    Rule(r"\bmusic\b", -12, "rights and model commoditization"),
    Rule(r"\bessay\b", -8, "ethics and policy risk"),
    Rule(r"\bstudent(s)?\b", -6, "b2c support burden"),
    Rule(r"\bjob seeker(s)?\b", -8, "b2c churn"),
    Rule(r"\binterview\b", -6, "b2c churn"),
    Rule(r"\bproptech\b", -18, "slow sales motion"),
    Rule(r"\bgovtech\b", -18, "procurement friction"),
    Rule(r"\bsalesforce\b", -12, "ecosystem dependency"),
    Rule(r"\bmall\b", -18, "large-account complexity"),
    Rule(r"\bfitness\b", -12, "ops-heavy vertical"),
    Rule(r"\bwellness\b", -8, "soft roi"),
    Rule(r"\bretail(er|ers)?\b", -12, "integration-heavy buyers"),
    Rule(r"\bhospitality\b", -10, "ops-heavy vertical"),
    Rule(r"\breal estate\b", -15, "compliance and integration load"),
    Rule(r"\bqa services\b", -20, "services business"),
    Rule(r"\bservices\b", -14, "human delivery burden"),
    Rule(r"\bvpn\b", -10, "trust and infra burden"),
    Rule(r"\bantivirus\b", -12, "security expectations"),
    Rule(r"\ball-in-one\b", -8, "broad scope"),
    Rule(r"\bplatform\b", -6, "platform ambition"),
    Rule(r"\bos\b", -5, "large product surface"),
    Rule(r"\berp\b", -12, "large product surface"),
    Rule(r"\bcrm\b", -8, "crowded category"),
    Rule(r"\bwhite-label\b", -4, "agency-style customization risk"),
]


def load_listings(db_path: Path) -> list[Listing]:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        """
        select
            id,
            name,
            asking_price,
            ttm_revenue,
            ttm_profit,
            profit_margin,
            multiple,
            business_type,
            url,
            scraped_at
        from listings
        where business_type = 'SaaS'
          and name is not null
          and trim(name) != ''
        """
    ).fetchall()
    conn.close()

    return [
        Listing(
            id=row["id"],
            name=row["name"],
            asking_price=row["asking_price"],
            ttm_revenue=row["ttm_revenue"],
            ttm_profit=row["ttm_profit"],
            profit_margin=row["profit_margin"],
            multiple=row["multiple"],
            business_type=row["business_type"],
            url=row["url"],
            scraped_at=row["scraped_at"],
        )
        for row in rows
    ]


def bounded_log_score(value: float | None, weight: float, cap: float) -> float:
    if not value or value <= 0:
        return 0.0
    return min(cap, math.log10(value + 1) * weight)


def apply_rules(name: str, rules: list[Rule]) -> tuple[float, list[str]]:
    total = 0.0
    labels: list[str] = []
    for rule in rules:
        if re.search(rule.pattern, name):
            total += rule.points
            labels.append(rule.label)
    return total, labels


def score_listing(listing: Listing) -> dict:
    name = listing.name.lower()
    reasons: list[str] = []

    validation = bounded_log_score(listing.ttm_revenue, weight=3.0, cap=18.0)
    validation += bounded_log_score(listing.ttm_profit, weight=2.0, cap=12.0)
    reasons.append(f"validation={validation:.1f}")

    economics = 0.0
    margin = listing.profit_margin or 0.0
    if margin >= 80:
        economics += 10
        reasons.append("very high margin")
    elif margin >= 60:
        economics += 8
        reasons.append("high margin")
    elif margin >= 40:
        economics += 5
        reasons.append("healthy margin")
    elif margin >= 25:
        economics += 2
    elif margin > 0:
        economics -= 6
        reasons.append("thin margin")

    if listing.multiple is not None:
        if listing.multiple <= 2:
            economics += 5
            reasons.append("low multiple")
        elif listing.multiple <= 3:
            economics += 4
        elif listing.multiple >= 8:
            economics -= 4
            reasons.append("high multiple")

    scale = 0.0
    revenue = listing.ttm_revenue or 0.0
    if 0 < revenue <= 500_000:
        scale += 10
        reasons.append("copyable scale")
    elif revenue <= 1_500_000:
        scale += 6
    elif revenue <= 3_000_000:
        scale += 1
    elif revenue > 3_000_000:
        scale -= 6
        reasons.append("likely needs team or sales org")

    positive_points, positive_labels = apply_rules(name, POSITIVE_RULES)
    negative_points, negative_labels = apply_rules(name, NEGATIVE_RULES)

    niche_bonus = 0.0
    if re.search(r"\bb2b\b", name):
        niche_bonus += 6
        reasons.append("explicit b2b")
    if re.search(r"\bfor (marketers|agencies|teams|brands|businesses|local service businesses)\b", name):
        niche_bonus += 6
        reasons.append("clear buyer segment")

    crowding = 0.0
    if re.search(r"\bai\b", name):
        crowding -= 2
        reasons.append("ai crowding")
    if re.search(r"\b(content|writing|shorts)\b", name):
        crowding -= 4
        reasons.append("commoditized content lane")

    score = 35.0 + validation + economics + scale + positive_points + negative_points + niche_bonus + crowding
    score = max(0.0, min(100.0, score))

    thesis = positive_labels + negative_labels
    thesis.extend(reasons)

    return {
        "id": listing.id,
        "name": listing.name,
        "solo_score": round(score, 1),
        "ttm_revenue": listing.ttm_revenue,
        "ttm_profit": listing.ttm_profit,
        "profit_margin": listing.profit_margin,
        "multiple": listing.multiple,
        "url": listing.url,
        "thesis": "; ".join(thesis[:8]),
    }


def export_csv(results: list[dict], export_path: Path) -> None:
    export_path.parent.mkdir(parents=True, exist_ok=True)
    with export_path.open("w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(
            csvfile,
            fieldnames=[
                "id",
                "name",
                "solo_score",
                "ttm_revenue",
                "ttm_profit",
                "profit_margin",
                "multiple",
                "url",
                "thesis",
            ],
        )
        writer.writeheader()
        writer.writerows(results)


def print_results(results: list[dict], top_n: int) -> None:
    print("=" * 110)
    print("TOP SOLO-FOUNDER OPPORTUNITIES")
    print("=" * 110)
    for index, row in enumerate(results[:top_n], start=1):
        revenue = row["ttm_revenue"] or 0
        profit = row["ttm_profit"] or 0
        margin = row["profit_margin"]
        margin_text = "n/a" if margin is None else f"{margin:.1f}%"
        multiple = row["multiple"]
        multiple_text = "n/a" if multiple is None else f"{multiple:.1f}x"
        print(f"{index:>2}. [{row['solo_score']:>5}] {row['name']}")
        print(
            f"    Revenue ${revenue:,.0f} | Profit ${profit:,.0f} | "
            f"Margin {margin_text} | Multiple {multiple_text}"
        )
        print(f"    Thesis: {row['thesis']}")
        print(f"    URL: {row['url']}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Rank SaaS listings for solo founders")
    parser.add_argument(
        "--db",
        default="data/listings.db",
        help="SQLite database path",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=15,
        help="Number of rows to print",
    )
    parser.add_argument(
        "--export",
        action="store_true",
        help="Write full ranking to CSV in data/exports",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    listings = load_listings(Path(args.db))
    results = [score_listing(listing) for listing in listings]
    results.sort(key=lambda item: item["solo_score"], reverse=True)

    print_results(results, args.top)

    if args.export:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        export_path = Path("data/exports") / f"solo_founder_opportunities_{timestamp}.csv"
        export_csv(results, export_path)
        print("\nExported:", export_path)


if __name__ == "__main__":
    main()
