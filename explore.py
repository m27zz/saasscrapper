#!/usr/bin/env python3
"""
HTML Explorer Script
Opens a browser, logs in automatically, then lets you explore and dump HTML.

Usage:
    python explore.py [url]

Commands (type in terminal while browser is open):
    dump    - Save current page HTML to file
    url     - Print current URL
    scroll  - Auto-scroll the page
    quit    - Close browser and exit
"""
import asyncio
import os
import sys
import random
from datetime import datetime

import yaml
from dotenv import load_dotenv
from playwright.async_api import async_playwright

# Load environment variables
load_dotenv()


async def human_type(page, selector: str, text: str):
    """Type text with human-like delays between keystrokes."""
    await page.click(selector)
    await asyncio.sleep(random.uniform(0.1, 0.3))

    for char in text:
        await page.type(selector, char, delay=random.uniform(50, 150))

    await asyncio.sleep(random.uniform(0.2, 0.5))


async def auto_login(page) -> bool:
    """Automatically log in to Acquire.com."""
    email = os.getenv("ACQUIRE_EMAIL")
    password = os.getenv("ACQUIRE_PASSWORD")

    if not email or not password:
        print("⚠️  No credentials in .env file, skipping auto-login")
        return False

    print("🔐 Attempting auto-login...")

    try:
        # Go to login page
        await page.goto("https://app.acquire.com/auth/login", wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(random.uniform(2, 4))

        # Wait for the page to fully render
        print("   ⏳ Waiting for login form...")

        # Look for email field with piedpiper placeholder
        email_selector = 'input[placeholder*="piedpiper"], input[placeholder*="email"], input[type="email"]'

        try:
            await page.wait_for_selector(email_selector, timeout=10000)
        except:
            # Fallback: find any text input that looks like email
            email_selector = 'input[type="text"], input[type="email"]'
            await page.wait_for_selector(email_selector, timeout=5000)

        # Type email with human-like behavior
        print("   📧 Entering email...")
        email_field = await page.query_selector(email_selector)
        if email_field:
            await email_field.click()
            await asyncio.sleep(random.uniform(0.2, 0.5))
            await email_field.fill("")  # Clear first
            for char in email:
                await email_field.type(char, delay=random.uniform(50, 120))
            await asyncio.sleep(random.uniform(0.3, 0.7))

        # Type password
        print("   🔑 Entering password...")
        password_selector = 'input[type="password"]'
        password_field = await page.query_selector(password_selector)
        if password_field:
            await password_field.click()
            await asyncio.sleep(random.uniform(0.2, 0.5))
            for char in password:
                await password_field.type(char, delay=random.uniform(50, 120))
            await asyncio.sleep(random.uniform(0.5, 1))

        # Click login button - try multiple selectors
        print("   🚀 Clicking login...")
        login_clicked = False

        # Try different button selectors
        button_selectors = [
            'button:has-text("Log in")',
            'button:has-text("Login")',
            'button[type="submit"]',
            'input[type="submit"]',
            'button.login-btn',
            'button.submit'
        ]

        for selector in button_selectors:
            try:
                btn = await page.query_selector(selector)
                if btn:
                    await btn.click()
                    login_clicked = True
                    break
            except:
                continue

        if not login_clicked:
            # Last resort: press Enter
            await page.keyboard.press("Enter")

        # Wait for navigation
        print("   ⏳ Waiting for redirect...")
        await asyncio.sleep(random.uniform(4, 6))

        # Check if logged in (URL should change)
        current_url = page.url
        if "auth/login" not in current_url and "login" not in current_url.lower():
            print("   ✅ Login successful!")
            return True
        else:
            print("   ⚠️  Still on login page - check browser for errors")
            return False

    except Exception as e:
        print(f"   ❌ Auto-login error: {e}")
        print("   💡 You can log in manually in the browser")
        return False


async def main():
    # Load config
    config_path = "config.yaml"
    if os.path.exists(config_path):
        with open(config_path) as f:
            config = yaml.safe_load(f)
    else:
        config = {}

    # Default URL
    start_url = sys.argv[1] if len(sys.argv) > 1 else "https://app.acquire.com/profitable-saas"

    print("=" * 60)
    print("🔍 SaaS Scrapper - HTML Explorer")
    print("=" * 60)
    print(f"\n📍 Starting URL: {start_url}")
    print("\n⚡ Commands:")
    print("   dump     - Save current page HTML")
    print("   list     - Dump the listing page HTML")
    print("   url      - Show current URL")
    print("   scroll   - Auto-scroll the page")
    print("   quit     - Exit")
    print("\n" + "=" * 60)

    async with async_playwright() as p:
        # Launch browser (visible mode for manual interaction)
        browser = await p.chromium.launch(
            headless=False,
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

        # Remove webdriver flag
        await context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
        """)

        page = await context.new_page()

        # Auto-login first
        logged_in = await auto_login(page)

        if logged_in:
            # Navigate to target page after login
            print(f"\n🌐 Navigating to {start_url}...")
            try:
                await page.goto(start_url, wait_until="domcontentloaded", timeout=60000)
            except Exception as e:
                print(f"⚠️  Navigation warning (continuing anyway): {e}")
        else:
            print(f"\n🌐 Opening {start_url} (login manually if needed)...")
            try:
                await page.goto(start_url, wait_until="domcontentloaded", timeout=60000)
            except Exception as e:
                print(f"⚠️  Navigation warning (continuing anyway): {e}")

        print("\n✅ Browser ready! Use commands below.")
        print("💡 Tip: The browser stays open until you type 'quit'.\n")

        # Ensure output directory exists
        os.makedirs("data/html_dumps", exist_ok=True)

        # Command loop
        while True:
            try:
                cmd = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: input(">>> ").strip().lower()
                )

                if cmd == "quit" or cmd == "q":
                    print("👋 Closing browser...")
                    break

                elif cmd == "url":
                    print(f"📍 Current URL: {page.url}")

                elif cmd == "dump":
                    await dump_html(page, "manual")

                elif cmd == "list":
                    # Wait for content to load
                    print("⏳ Waiting for page content...")
                    await asyncio.sleep(3)  # Wait for SPA rendering
                    await dump_html(page, "listing_page")

                elif cmd == "scroll":
                    print("📜 Scrolling page...")
                    for i in range(5):
                        await page.mouse.wheel(0, 500)
                        await asyncio.sleep(0.5)
                    print("✅ Done scrolling")

                elif cmd == "help":
                    print("Commands: dump, list, url, scroll, quit")

                elif cmd:
                    print(f"❓ Unknown command: {cmd}")
                    print("   Type 'help' for available commands")

            except KeyboardInterrupt:
                print("\n👋 Interrupted, closing...")
                break
            except Exception as e:
                print(f"❌ Error: {e}")

        await browser.close()

    print("\n✅ Explorer closed.")


async def dump_html(page, prefix: str):
    """Save current page HTML to file."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"data/html_dumps/{prefix}_{timestamp}.html"

    html = await page.content()

    with open(filename, "w", encoding="utf-8") as f:
        f.write(html)

    size_kb = len(html) / 1024
    print(f"💾 Saved: {filename} ({size_kb:.1f} KB)")

    # Also print some quick stats
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "lxml")

    # Try to find listing cards (we'll refine selectors later)
    cards = soup.select("[class*='card'], [class*='listing'], [class*='item']")
    links = soup.select("a[href*='/startup/']")

    print(f"   📊 Found {len(cards)} potential cards, {len(links)} startup links")

    return filename


if __name__ == "__main__":
    asyncio.run(main())
