"""Data extraction from Acquire.com listing pages."""
import re
import os
from typing import Optional
from dataclasses import dataclass, field, asdict
from bs4 import BeautifulSoup
from playwright.async_api import Page


@dataclass
class ListingCard:
    """Basic data from a listing card on the browse page."""
    url: str
    listing_id: str = ""
    title: str = ""
    business_type: str = ""
    ttm_revenue: Optional[float] = None
    ttm_profit: Optional[float] = None
    asking_price: Optional[float] = None

    # Calculated
    profit_margin: Optional[float] = None
    multiple: Optional[float] = None


@dataclass
class ListingDetail:
    """Full data from a listing detail page."""
    url: str
    listing_id: str = ""
    title: str = ""
    description: str = ""
    business_type: str = ""
    location: str = ""

    # Financials
    asking_price: Optional[float] = None
    ttm_revenue: Optional[float] = None
    ttm_profit: Optional[float] = None
    last_month_revenue: Optional[float] = None
    last_month_profit: Optional[float] = None

    # Multiples
    profit_multiple: Optional[float] = None
    revenue_multiple: Optional[float] = None

    # Growth & Retention
    annual_growth_rate: Optional[float] = None
    churn_rate: str = ""
    arr: Optional[float] = None
    mrr: Optional[float] = None

    # Company Info
    customers: str = ""
    date_founded: str = ""
    team_size: str = ""
    business_model: str = ""
    tech_stack: list = field(default_factory=list)
    competitors: list = field(default_factory=list)
    growth_opportunities: list = field(default_factory=list)
    key_assets: list = field(default_factory=list)

    # Calculated
    profit_margin: Optional[float] = None
    age_months: Optional[int] = None

    raw_html: Optional[str] = None


class ListingExtractor:
    """Extracts listing data from Acquire.com pages."""

    def parse_currency(self, text: str) -> Optional[float]:
        """Parse currency string to float. Handles $110k, $2.4M, etc."""
        if not text:
            return None

        text = text.strip().upper()

        # Handle multipliers
        multiplier = 1
        if 'K' in text:
            multiplier = 1_000
            text = text.replace('K', '')
        elif 'M' in text:
            multiplier = 1_000_000
            text = text.replace('M', '')
        elif 'B' in text:
            multiplier = 1_000_000_000
            text = text.replace('B', '')

        # Remove currency symbols, commas, spaces
        cleaned = re.sub(r"[^\d.]", "", text)

        try:
            return float(cleaned) * multiplier
        except ValueError:
            return None

    def parse_percentage(self, text: str) -> Optional[float]:
        """Parse percentage string to float."""
        if not text:
            return None
        cleaned = re.sub(r"[^\d.]", "", text)
        try:
            return float(cleaned)
        except ValueError:
            return None

    def extract_listing_id(self, url: str) -> str:
        """Extract listing ID from URL."""
        # URL format: /startup/{user_id}/{listing_id}?source=...
        match = re.search(r'/startup/[^/]+/([^?]+)', url)
        return match.group(1) if match else ""

    def extract_cards_from_html(self, html: str) -> list[ListingCard]:
        """Extract all listing cards from a browse page HTML."""
        soup = BeautifulSoup(html, "lxml")
        cards = soup.select('a.marketplace-card')

        listings = []
        for card in cards:
            href = card.get('href', '')
            if not href or '/startup/' not in href:
                continue

            listing = ListingCard(
                url=f"https://app.acquire.com{href.split('?')[0]}",
                listing_id=self.extract_listing_id(href),
            )

            # Extract title/description
            title_el = card.select_one('.marketplace-card__description span.header-h6')
            if title_el:
                listing.title = title_el.get_text(strip=True)

            # Extract business type
            type_el = card.select_one('.type-card span.header-h4')
            if type_el:
                listing.business_type = type_el.get_text(strip=True)

            # Extract metrics from footer
            metrics = card.select('.marketplace-info-item')
            for metric in metrics:
                label_el = metric.select_one('span.special-listing-title')
                value_el = metric.select_one('span.header-h3')

                if label_el and value_el:
                    label = label_el.get_text(strip=True).upper()
                    value = value_el.get_text(strip=True)

                    if 'REVENUE' in label:
                        listing.ttm_revenue = self.parse_currency(value)
                    elif 'PROFIT' in label:
                        listing.ttm_profit = self.parse_currency(value)
                    elif 'PRICE' in label:
                        listing.asking_price = self.parse_currency(value)

            # Calculate margin and multiple
            if listing.ttm_revenue and listing.ttm_profit:
                listing.profit_margin = (listing.ttm_profit / listing.ttm_revenue) * 100

            if listing.ttm_profit and listing.asking_price:
                listing.multiple = listing.asking_price / listing.ttm_profit

            listings.append(listing)

        return listings

    async def extract_cards_from_page(self, page: Page) -> list[ListingCard]:
        """Extract listing cards from current page."""
        html = await page.content()
        return self.extract_cards_from_html(html)

    def extract_detail_from_html(self, html: str, url: str = "") -> ListingDetail:
        """Extract full details from a listing detail page HTML."""
        soup = BeautifulSoup(html, "lxml")

        detail = ListingDetail(url=url, raw_html=html)
        detail.listing_id = self.extract_listing_id(url)

        # Title - usually in h1 or specific class
        title_el = soup.select_one('h1, .startup-title, .listing-title')
        if title_el:
            detail.title = title_el.get_text(strip=True)

        # Helper to find value by label
        def find_value(label: str) -> str:
            el = soup.find(string=lambda t: t and label in t if t else False)
            if el and el.parent and el.parent.parent:
                # Get all text from parent container, remove label
                container = el.parent.parent
                for sibling in container.find_all(['span', 'div', 'p']):
                    text = sibling.get_text(strip=True)
                    if text and text != label and label not in text:
                        return text
            return ""

        # Financial metrics
        asking = find_value('Asking Price')
        if asking:
            detail.asking_price = self.parse_currency(asking)

        ttm_rev = find_value('TTM Revenue') or find_value('TTM revenue')
        if ttm_rev:
            detail.ttm_revenue = self.parse_currency(ttm_rev)

        ttm_profit = find_value('TTM Profit') or find_value('TTM profit')
        if ttm_profit:
            detail.ttm_profit = self.parse_currency(ttm_profit)

        # Growth and retention
        growth = find_value('Annual Growth') or find_value('growth rate')
        if growth:
            detail.annual_growth_rate = self.parse_percentage(growth)

        detail.churn_rate = find_value('Churn')
        detail.customers = find_value('Customers')

        # Company info
        detail.date_founded = find_value('Date founded')
        detail.team_size = find_value('Team size')
        detail.business_model = find_value('Business model')

        # Tech stack - often in a list
        tech_section = soup.find(string=lambda t: t and 'Tech stack' in t if t else False)
        if tech_section:
            parent = tech_section.parent
            while parent and parent.name != 'div':
                parent = parent.parent
            if parent:
                tech_items = parent.find_all(['span', 'li', 'div'], class_=lambda c: c and 'tag' in ' '.join(c) if c else False)
                detail.tech_stack = [item.get_text(strip=True) for item in tech_items if item.get_text(strip=True)]

        # Calculate derived values
        if detail.ttm_revenue and detail.ttm_profit:
            detail.profit_margin = (detail.ttm_profit / detail.ttm_revenue) * 100

        if detail.asking_price and detail.ttm_profit:
            detail.profit_multiple = detail.asking_price / detail.ttm_profit

        if detail.asking_price and detail.ttm_revenue:
            detail.revenue_multiple = detail.asking_price / detail.ttm_revenue

        return detail

    async def extract_detail_from_page(self, page: Page) -> ListingDetail:
        """Extract full details from current detail page."""
        html = await page.content()
        return self.extract_detail_from_html(html, page.url)

    def save_html_dump(self, html: str, filename: str, output_dir: str = "data/html_dumps"):
        """Save HTML to file for analysis."""
        os.makedirs(output_dir, exist_ok=True)
        filepath = os.path.join(output_dir, filename)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(html)
        return filepath
