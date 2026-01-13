#!/usr/bin/env python3
"""
SaaS Scraper - Main scraping script
Scrapes Acquire.com profitable SaaS listings with human-like behavior.

Usage:
    python scrape.py              # Scrape and score all listings
    python scrape.py --export     # Also export to CSV
    python scrape.py --limit 10   # Limit to N listings
"""
import asyncio
import argparse
import os
import sys
import random
from datetime import datetime
from dataclasses import asdict

import yaml
from dotenv import load_dotenv
from playwright.async_api import async_playwright

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from scraper.extractor import ListingExtractor, ListingCard
from scraper.human_like import HumanLikeBehavior
from scoring.engine import ScoringEngine
from storage.db import Database

load_dotenv()


async def auto_login(page) -> bool:
    """Log in to Acquire.com."""
    email = os.getenv("ACQUIRE_EMAIL")
    password = os.getenv("ACQUIRE_PASSWORD")

    if not email or not password:
        print("⚠️  No credentials in .env, skipping login")
        return False

    print("🔐 Logging in...")

    try:
        await page.goto("https://app.acquire.com/auth/login", wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(random.uniform(2, 3))

        # Find and fill email
        email_field = await page.query_selector('input[placeholder*="piedpiper"], input[type="email"]')
        if email_field:
            await email_field.click()
            await asyncio.sleep(0.3)
            for char in email:
                await email_field.type(char, delay=random.uniform(50, 100))

        await asyncio.sleep(random.uniform(0.5, 1))

        # Find and fill password
        password_field = await page.query_selector('input[type="password"]')
        if password_field:
            await password_field.click()
            await asyncio.sleep(0.3)
            for char in password:
                await password_field.type(char, delay=random.uniform(50, 100))

        await asyncio.sleep(0.5)

        # Click login
        await page.keyboard.press("Enter")
        await asyncio.sleep(random.uniform(3, 5))

        if "auth/login" not in page.url:
            print("   ✅ Login successful!")
            return True

    except Exception as e:
        print(f"   ❌ Login error: {e}")

    return False


async def scrape_listings(config: dict, limit: int = 0) -> list[ListingCard]:
    """Scrape all listings from profitable SaaS page."""
    extractor = ListingExtractor()
    human = HumanLikeBehavior(config)
    all_listings = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=config.get("scraper", {}).get("browser", {}).get("headless", False),
            slow_mo=50,
            args=["--disable-blink-features=AutomationControlled"],
        )

        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
        )

        await context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
        """)

        page = await context.new_page()

        # Login
        await auto_login(page)

        # Navigate to profitable SaaS
        target_url = config.get("scraper", {}).get("targets", {}).get(
            "profitable_saas", "https://app.acquire.com/profitable-saas"
        )
        print(f"\n🌐 Navigating to {target_url}...")
        await page.goto(target_url, wait_until="domcontentloaded", timeout=60000)
        await asyncio.sleep(3)

        # Scroll to load more listings
        print("📜 Scrolling to load listings...")
        scroll_count = 0
        max_scrolls = 20
        last_count = 0

        while scroll_count < max_scrolls:
            await human.human_scroll(page, scroll_times=3)
            await asyncio.sleep(random.uniform(1, 2))

            # Extract current listings
            html = await page.content()
            listings = extractor.extract_cards_from_html(html)
            current_count = len(listings)

            print(f"   Found {current_count} listings...")

            # Check if we have enough or no more loading
            if limit and current_count >= limit:
                break
            if current_count == last_count:
                scroll_count += 1
            else:
                scroll_count = 0
                last_count = current_count

            if scroll_count >= 3:  # No new listings after 3 scrolls
                break

        # Final extraction
        html = await page.content()
        all_listings = extractor.extract_cards_from_html(html)

        if limit:
            all_listings = all_listings[:limit]

        print(f"\n✅ Extracted {len(all_listings)} total listings")

        await browser.close()

    return all_listings


def score_listings(listings: list[ListingCard], config: dict) -> list[dict]:
    """Score all listings and return sorted results."""
    scorer = ScoringEngine(config)
    scored = []

    for listing in listings:
        result = scorer.calculate_total(
            margin_pct=listing.profit_margin,
            multiple=listing.multiple,
            # recurring_pct=None,  # Not available from card
            # age_months=None,
        )

        scored.append({
            **asdict(listing),
            "score": result.total_score,
            "grade": result.grade,
            "red_flags": result.red_flags,
        })

    # Sort by score descending
    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored


def save_to_db(listings: list[dict], db: Database):
    """Save listings to database."""
    for listing in listings:
        # Remove raw_html and red_flags for DB storage
        data = {k: v for k, v in listing.items() if k not in ["raw_html", "red_flags", "score", "grade"]}
        db.add_listing(data)


def export_to_csv(listings: list[dict], filepath: str = "data/exports/listings.csv"):
    """Export scored listings to CSV."""
    import csv
    os.makedirs(os.path.dirname(filepath), exist_ok=True)

    fieldnames = [
        "grade", "score", "title", "business_type",
        "ttm_revenue", "ttm_profit", "asking_price",
        "profit_margin", "multiple", "url", "red_flags"
    ]

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()

        for listing in listings:
            row = {**listing}
            row["red_flags"] = "; ".join(listing.get("red_flags", []))
            writer.writerow(row)

    print(f"📁 Exported to {filepath}")


def print_results(scored: list[dict], top_n: int = 10):
    """Print top scored listings."""
    print("\n" + "=" * 70)
    print(f"🏆 TOP {top_n} SAAS OPPORTUNITIES")
    print("=" * 70)

    for i, listing in enumerate(scored[:top_n], 1):
        grade = listing["grade"]
        score = listing["score"]
        title = listing["title"][:50]
        revenue = listing["ttm_revenue"]
        profit = listing["ttm_profit"]
        price = listing["asking_price"]
        margin = listing["profit_margin"]
        multiple = listing["multiple"]
        flags = listing.get("red_flags", [])

        # Grade emoji
        grade_emoji = {"A": "🌟", "B": "✅", "C": "🟡", "D": "🟠", "F": "🔴"}.get(grade, "⚪")

        print(f"\n{i}. {grade_emoji} [{grade}] Score: {score:.0f}")
        print(f"   {title}")
        print(f"   💰 Revenue: ${revenue:,.0f} | Profit: ${profit:,.0f} | Price: ${price:,.0f}")
        print(f"   📊 Margin: {margin:.1f}% | Multiple: {multiple:.1f}x")
        if flags:
            print(f"   ⚠️  {', '.join(flags)}")

    print("\n" + "=" * 70)


async def main():
    parser = argparse.ArgumentParser(description="Scrape Acquire.com SaaS listings")
    parser.add_argument("--export", action="store_true", help="Export to CSV")
    parser.add_argument("--limit", type=int, default=0, help="Limit number of listings")
    parser.add_argument("--top", type=int, default=10, help="Show top N results")
    args = parser.parse_args()

    # Load config
    with open("config.yaml") as f:
        config = yaml.safe_load(f)

    # Scrape
    print("🚀 Starting SaaS Scraper...")
    listings = await scrape_listings(config, limit=args.limit)

    if not listings:
        print("❌ No listings found")
        return

    # Score
    print("\n📊 Scoring listings...")
    scored = score_listings(listings, config)

    # Save to DB
    print("\n💾 Saving to database...")
    db = Database(config.get("storage", {}).get("database", "data/listings.db"))
    save_to_db(scored, db)

    # Print results
    print_results(scored, top_n=args.top)

    # Export
    if args.export:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        export_to_csv(scored, f"data/exports/listings_{timestamp}.csv")

    print("\n✅ Done!")


if __name__ == "__main__":
    asyncio.run(main())
