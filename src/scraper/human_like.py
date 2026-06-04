"""Human-like behavior simulation for anti-detection."""
import asyncio
import random
from typing import Optional
from playwright.async_api import Page


class HumanLikeBehavior:
    """Simulates human-like browsing behavior."""

    def __init__(self, config: dict):
        delays = config.get("scraper", {}).get("delays", {})
        self.min_page_delay = delays.get("min_page_delay", 3.0)
        self.max_page_delay = delays.get("max_page_delay", 8.0)
        self.min_action_delay = delays.get("min_action_delay", 0.5)
        self.max_action_delay = delays.get("max_action_delay", 2.0)
        self.scroll_delay = delays.get("scroll_delay", 0.3)

    async def random_delay(self, min_s: Optional[float] = None, max_s: Optional[float] = None):
        """Wait a random amount of time."""
        min_delay = min_s or self.min_action_delay
        max_delay = max_s or self.max_action_delay
        delay = random.uniform(min_delay, max_delay)
        await asyncio.sleep(delay)

    async def page_delay(self):
        """Wait between page navigations."""
        delay = random.uniform(self.min_page_delay, self.max_page_delay)
        print(f"  ⏳ Waiting {delay:.1f}s before next action...")
        await asyncio.sleep(delay)

    async def human_scroll(self, page: Page, scroll_times: int = 3):
        """Scroll the page like a human would."""
        for i in range(scroll_times):
            # Random scroll distance
            scroll_distance = random.randint(200, 500)
            await page.mouse.wheel(0, scroll_distance)
            # Some pages use a custom scrolling container instead of window.
            await page.evaluate(
                """(distance) => {
                    window.scrollBy(0, distance);

                    const candidates = [...document.querySelectorAll("div, main, section")];
                    const scrollables = candidates.filter((el) => {
                        const style = window.getComputedStyle(el);
                        const isScrollable = /(auto|scroll)/.test(style.overflowY);
                        return isScrollable && el.scrollHeight > el.clientHeight;
                    });

                    if (scrollables.length > 0) {
                        scrollables.sort((a, b) => b.scrollHeight - a.scrollHeight);
                        scrollables[0].scrollBy(0, distance);
                    }
                }""",
                scroll_distance,
            )
            await asyncio.sleep(self.scroll_delay + random.uniform(0, 0.3))

    async def random_mouse_move(self, page: Page):
        """Move mouse to random position."""
        viewport = page.viewport_size
        if viewport:
            x = random.randint(100, viewport["width"] - 100)
            y = random.randint(100, viewport["height"] - 100)
            await page.mouse.move(x, y)
            await self.random_delay(0.1, 0.3)

    async def human_click(self, page: Page, selector: str):
        """Click an element with human-like behavior."""
        # First move mouse near element
        element = await page.query_selector(selector)
        if element:
            box = await element.bounding_box()
            if box:
                # Move to element with slight offset
                x = box["x"] + box["width"] / 2 + random.randint(-5, 5)
                y = box["y"] + box["height"] / 2 + random.randint(-5, 5)
                await page.mouse.move(x, y)
                await self.random_delay(0.1, 0.3)
                await page.mouse.click(x, y)

    async def simulate_reading(self, page: Page, duration_range: tuple = (2, 5)):
        """Simulate reading a page with scrolling and pauses."""
        # Initial pause (reading top of page)
        await self.random_delay(*duration_range)

        # Scroll down a bit
        await self.human_scroll(page, scroll_times=random.randint(1, 3))

        # Pause again (reading middle)
        await self.random_delay(1, 3)

        # Maybe move mouse
        if random.random() > 0.5:
            await self.random_mouse_move(page)
