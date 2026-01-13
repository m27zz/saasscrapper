"""Database operations for listings."""
import os
from typing import Optional
from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from .models import Base, Listing, Score, RawData


class Database:
    """Database manager for listings storage."""

    def __init__(self, db_path: str = "data/listings.db"):
        # Ensure data directory exists
        os.makedirs(os.path.dirname(db_path), exist_ok=True)

        self.db_path = db_path
        self.engine = create_engine(f"sqlite:///{db_path}", echo=False)
        self.SessionLocal = sessionmaker(bind=self.engine)

        # Create tables if they don't exist
        Base.metadata.create_all(self.engine)

    def get_session(self) -> Session:
        """Get a new database session."""
        return self.SessionLocal()

    def add_listing(self, data: dict, raw_html: Optional[str] = None) -> Listing:
        """Add or update a listing."""
        with self.get_session() as session:
            # Check if listing exists
            existing = session.query(Listing).filter_by(url=data.get("url")).first()

            if existing:
                # Update existing
                for key, value in data.items():
                    if hasattr(existing, key) and value is not None:
                        setattr(existing, key, value)
                existing.updated_at = datetime.utcnow()
                listing = existing
            else:
                # Create new
                listing = Listing(**{k: v for k, v in data.items() if hasattr(Listing, k)})
                session.add(listing)

            session.commit()

            # Store raw HTML if provided
            if raw_html:
                self._store_raw_html(session, listing.id, data.get("url"), raw_html)

            session.refresh(listing)
            return listing

    def _store_raw_html(self, session: Session, listing_id: int, url: str, html: str):
        """Store raw HTML for a listing."""
        existing = session.query(RawData).filter_by(listing_id=listing_id).first()

        if existing:
            existing.html_content = html
            existing.captured_at = datetime.utcnow()
        else:
            raw_data = RawData(
                listing_id=listing_id,
                page_url=url,
                html_content=html
            )
            session.add(raw_data)

        session.commit()

    def add_score(self, listing_id: int, scores: dict) -> Score:
        """Add a score for a listing."""
        with self.get_session() as session:
            score = Score(listing_id=listing_id, **scores)
            session.add(score)
            session.commit()
            session.refresh(score)
            return score

    def get_all_listings(self) -> list[Listing]:
        """Get all listings."""
        with self.get_session() as session:
            return session.query(Listing).all()

    def get_top_listings(self, limit: int = 10) -> list[tuple[Listing, Score]]:
        """Get top scored listings."""
        with self.get_session() as session:
            results = (
                session.query(Listing, Score)
                .join(Score)
                .order_by(Score.total_score.desc())
                .limit(limit)
                .all()
            )
            return results

    def export_to_csv(self, filepath: str = "data/exports/listings.csv"):
        """Export all listings to CSV."""
        import csv
        os.makedirs(os.path.dirname(filepath), exist_ok=True)

        with self.get_session() as session:
            listings = session.query(Listing).all()

            if not listings:
                print("No listings to export.")
                return

            fieldnames = [
                "id", "url", "name", "asking_price", "ttm_revenue",
                "ttm_profit", "profit_margin", "multiple", "business_type",
                "age_months", "scraped_at"
            ]

            with open(filepath, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()

                for listing in listings:
                    writer.writerow({
                        field: getattr(listing, field, None)
                        for field in fieldnames
                    })

            print(f"✅ Exported {len(listings)} listings to {filepath}")
