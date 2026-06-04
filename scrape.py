#!/usr/bin/env python3
"""
SaaS Scraper - Main scraping script

Two modes:

    Cards mode (default):
        python scrape.py                # Scrape all card-level listings
        python scrape.py --limit 50     # Limit to N listings
        Output: data/exports/cards_TIMESTAMP.json

    Enrich mode:
        python scrape.py --enrich data/selections/picks.json
        Visits each listing's detail page and extracts full info.
        Output: data/exports/details_TIMESTAMP.json
"""
import asyncio
import argparse
import json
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

from scraper.extractor import ListingExtractor, ListingCard, ListingDetail
from scraper.human_like import HumanLikeBehavior
from storage.db import Database

load_dotenv()


def is_auth_page(url: str) -> bool:
    """Return True if URL is an authentication page."""
    lowered = url.lower()
    auth_markers = ["/signin", "/auth/login", "/login", "/signup", "/restore-password"]
    return any(marker in lowered for marker in auth_markers)


async def wait_for_manual_login(page, timeout_seconds: int = 180) -> bool:
    """Wait for user to complete login manually in the visible browser."""
    print(
        "🔐 Auto-login failed. Complete login manually in browser "
        f"(waiting up to {timeout_seconds}s)..."
    )
    for _ in range(timeout_seconds):
        if not is_auth_page(page.url):
            return True
        await asyncio.sleep(1)
    return False


async def auto_login(page) -> bool:
    """Log in to Acquire.com."""
    email = os.getenv("ACQUIRE_EMAIL")
    password = os.getenv("ACQUIRE_PASSWORD")

    if not email or not password:
        print("⚠️  No credentials in .env, skipping login")
        return False

    print("🔐 Logging in...")

    try:
        # Acquire uses /signin route in current UI.
        await page.goto(
            "https://app.acquire.com/signin?route=/profitable-saas",
            wait_until="domcontentloaded",
            timeout=30000,
        )
        await asyncio.sleep(random.uniform(1.5, 2.5))

        email_selector = (
            'input[placeholder*="piedpiper"], input[type="email"], input[inputmode="email"]'
        )
        password_selector = 'input[type="password"]'

        await page.wait_for_selector(email_selector, timeout=12000)
        await page.wait_for_selector(password_selector, timeout=12000)

        # Fill email/password with human-like typing.
        email_field = await page.query_selector(email_selector)
        password_field = await page.query_selector(password_selector)
        if not email_field or not password_field:
            print("   ❌ Login form not found")
            return False

        await email_field.click()
        await email_field.fill("")
        for char in email:
            await email_field.type(char, delay=random.uniform(40, 90))

        await asyncio.sleep(random.uniform(0.3, 0.7))

        await password_field.click()
        await password_field.fill("")
        for char in password:
            await password_field.type(char, delay=random.uniform(40, 90))

        await asyncio.sleep(random.uniform(0.4, 0.8))

        # Prefer clicking explicit button over Enter for SPA forms.
        button_selectors = [
            'button:has-text("Log in")',
            'button:has-text("Sign in")',
            'button[type="submit"]',
            ".btn-action.sign-in",
        ]
        clicked = False
        for selector in button_selectors:
            btn = await page.query_selector(selector)
            if btn and await btn.is_enabled():
                await btn.click()
                clicked = True
                break

        if not clicked:
            await page.keyboard.press("Enter")

        await asyncio.sleep(random.uniform(4, 6))

        if not is_auth_page(page.url):
            print("   ✅ Login successful!")
            return True

        print(f"   ❌ Login not completed. Current URL: {page.url}")

    except Exception as e:
        print(f"   ❌ Login error: {e}")

    return False


async def open_browser_context(config: dict):
    """Create a playwright browser + page, log in, and return (playwright, browser, page)."""
    headless_mode = config.get("scraper", {}).get("browser", {}).get("headless", False)
    p = await async_playwright().start()
    browser = await p.chromium.launch(
        headless=headless_mode,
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
    await context.add_init_script(
        "Object.defineProperty(navigator, 'webdriver', { get: () => undefined });"
    )
    page = await context.new_page()

    logged_in = await auto_login(page)
    return p, browser, page, logged_in, headless_mode


async def ensure_authenticated(page, target_url: str, logged_in: bool, headless_mode: bool) -> bool:
    """Navigate to target_url and ensure we land on an authenticated page."""
    await page.goto(target_url, wait_until="domcontentloaded", timeout=60000)
    await asyncio.sleep(random.uniform(2.5, 4.0))

    if not is_auth_page(page.url):
        return True

    manual_login_ok = False
    if not headless_mode:
        manual_login_ok = await wait_for_manual_login(page)
        if manual_login_ok:
            print("✅ Manual login detected. Continuing...")
            await page.goto(target_url, wait_until="domcontentloaded", timeout=60000)
            await asyncio.sleep(random.uniform(2.5, 4.0))

    if is_auth_page(page.url):
        print(f"❌ Not authenticated after navigation: {page.url}")
        if not logged_in and not manual_login_ok:
            print("   ℹ️  Check ACQUIRE_EMAIL / ACQUIRE_PASSWORD in .env (or MFA/captcha).")
        return False

    return True


async def scrape_listings(config: dict, limit: int = 0) -> list[ListingCard]:
    """Scrape card-level listings from the profitable SaaS browse page."""
    extractor = ListingExtractor()
    human = HumanLikeBehavior(config)
    all_listings: list[ListingCard] = []

    p, browser, page, logged_in, headless_mode = await open_browser_context(config)

    try:
        target_url = config.get("scraper", {}).get("targets", {}).get(
            "profitable_saas", "https://app.acquire.com/profitable-saas"
        )
        print(f"\n🌐 Navigating to {target_url}...")

        if not await ensure_authenticated(page, target_url, logged_in, headless_mode):
            return []

        async def wait_for_cards(timeout_ms: int = 20000) -> bool:
            selectors = [
                "a.marketplace-card",
                ".marketplace-card",
                "a[href*='/startup/']",
            ]
            for selector in selectors:
                try:
                    await page.wait_for_selector(selector, timeout=timeout_ms)
                    return True
                except Exception:
                    continue
            return False

        print("📜 Scrolling to load listings...")
        cards_ready = await wait_for_cards(timeout_ms=20000)
        if not cards_ready:
            print("⚠️  Listing cards not detected; attempting recovery scroll...")
            await human.human_scroll(page, scroll_times=8)
            cards_ready = await wait_for_cards(timeout_ms=15000)

        if not cards_ready:
            html = await page.content()
            os.makedirs("data/html_dumps", exist_ok=True)
            dump_path = f"data/html_dumps/scrape_no_cards_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
            with open(dump_path, "w", encoding="utf-8") as f:
                f.write(html)
            print(f"❌ No listing cards found. HTML dumped to {dump_path}")
            print(f"   Current URL: {page.url}")
            return []

        no_growth_rounds = 0
        max_scrolls = 20
        last_count = 0

        while no_growth_rounds < max_scrolls:
            await human.human_scroll(page, scroll_times=3)
            await asyncio.sleep(random.uniform(1, 2))

            html = await page.content()
            listings = extractor.extract_cards_from_html(html)
            current_count = len(listings)

            print(f"   Found {current_count} listings...")

            if limit and current_count >= limit:
                break
            if current_count == last_count:
                no_growth_rounds += 1
            else:
                no_growth_rounds = 0
                last_count = current_count

            if no_growth_rounds >= 3:
                break

        html = await page.content()
        all_listings = extractor.extract_cards_from_html(html)
        if limit:
            all_listings = all_listings[:limit]

        print(f"\n✅ Extracted {len(all_listings)} total listings")

    finally:
        await browser.close()
        await p.stop()

    return all_listings


async def enrich_listings(config: dict, urls: list[str]) -> list[ListingDetail]:
    """Visit each detail-page URL and extract full ListingDetail info."""
    extractor = ListingExtractor()
    human = HumanLikeBehavior(config)
    details: list[ListingDetail] = []

    delays = config.get("scraper", {}).get("delays", {})
    min_delay = delays.get("min_page_delay", 3.0)
    max_delay = delays.get("max_page_delay", 8.0)

    p, browser, page, logged_in, headless_mode = await open_browser_context(config)

    try:
        # Authenticate first via the marketplace page
        target_url = config.get("scraper", {}).get("targets", {}).get(
            "profitable_saas", "https://app.acquire.com/profitable-saas"
        )
        if not await ensure_authenticated(page, target_url, logged_in, headless_mode):
            return []

        total = len(urls)
        for i, url in enumerate(urls, 1):
            print(f"\n[{i}/{total}] 🔎 {url}")
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=60000)
                await asyncio.sleep(random.uniform(2.5, 4.0))

                if is_auth_page(page.url):
                    print("   ⚠️  Hit auth page — session may have expired. Stopping.")
                    break

                # Light scroll to trigger any lazy-loaded sections
                await human.human_scroll(page, scroll_times=2)
                await asyncio.sleep(random.uniform(1.0, 2.0))

                detail = await extractor.extract_detail_from_page(page)
                details.append(detail)
                print(f"   ✅ {detail.title or '(no title)'}")

            except Exception as e:
                print(f"   ❌ Error: {e}")

            # Human-like delay between detail pages
            wait = random.uniform(min_delay, max_delay)
            print(f"   ⏳ Waiting {wait:.1f}s...")
            await asyncio.sleep(wait)

    finally:
        await browser.close()
        await p.stop()

    return details


def export_cards_to_json(listings: list[ListingCard], filepath: str) -> str:
    """Export card-level listings to JSON for downstream selection."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    payload = {
        "scraped_at": datetime.now().isoformat(),
        "count": len(listings),
        "listings": [asdict(l) for l in listings],
    }
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"📁 Exported {len(listings)} cards to {filepath}")
    return filepath


def export_details_to_json(details: list[ListingDetail], filepath: str) -> str:
    """Export enriched detail listings to JSON (raw_html stripped)."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    payload = {
        "scraped_at": datetime.now().isoformat(),
        "count": len(details),
        "listings": [
            {k: v for k, v in asdict(d).items() if k != "raw_html"}
            for d in details
        ],
    }
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"📁 Exported {len(details)} detailed listings to {filepath}")
    return filepath


def load_enrichment_urls(filepath: str) -> list[str]:
    """Load a list of listing URLs from a JSON selection file.

    Accepts:
      - {"listings"|"picks"|"selections"|"items": [{"url": ...}, ...]}
      - [{"url": ...}, ...]
      - ["https://...", ...]
    """
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)

    items = None
    if isinstance(data, dict):
        for key in ("listings", "picks", "selections", "items"):
            if key in data and isinstance(data[key], list):
                items = data[key]
                break
    elif isinstance(data, list):
        items = data

    if items is None:
        raise ValueError(
            f"Unrecognized selection file structure in {filepath}. "
            "Expected a list, or an object with a 'listings'/'picks'/'selections'/'items' key."
        )

    urls: list[str] = []
    for item in items:
        if isinstance(item, str):
            urls.append(item)
        elif isinstance(item, dict) and item.get("url"):
            urls.append(item["url"])

    return urls


async def main():
    parser = argparse.ArgumentParser(description="Scrape Acquire.com SaaS listings")
    parser.add_argument(
        "--enrich",
        metavar="FILE",
        help="Enrich mode: read URLs from JSON file and scrape each detail page",
    )
    parser.add_argument("--limit", type=int, default=0, help="Limit number of listings (cards mode)")
    args = parser.parse_args()

    with open("config.yaml") as f:
        config = yaml.safe_load(f)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    if args.enrich:
        print(f"🚀 Enrich mode — loading selections from {args.enrich}")
        urls = load_enrichment_urls(args.enrich)
        if not urls:
            print("❌ No URLs found in selection file")
            return
        print(f"   {len(urls)} listings to enrich")

        details = await enrich_listings(config, urls)
        if not details:
            print("❌ No details extracted")
            return

        out = f"data/exports/details_{timestamp}.json"
        export_details_to_json(details, out)
        print(f"\n✅ Done! Detailed data ready at {out}")
        return

    # Cards mode (default)
    print("🚀 Cards mode — scraping listing cards...")
    listings = await scrape_listings(config, limit=args.limit)

    if not listings:
        print("❌ No listings found")
        return

    out = f"data/exports/cards_{timestamp}.json"
    export_cards_to_json(listings, out)

    # Save to DB for history
    print("\n💾 Saving to database...")
    db = Database(config.get("storage", {}).get("database", "data/listings.db"))
    for listing in listings:
        data = asdict(listing)
        if "title" in data and "name" not in data:
            data["name"] = data["title"]
        db.add_listing(data)

    print(f"\n✅ Done! Cards data ready at {out}")
    print(f"   Next step: open Claude Code, ask it to read {out} and pick candidates.")


if __name__ == "__main__":
    asyncio.run(main())
