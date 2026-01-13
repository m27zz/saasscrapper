"""SQLAlchemy models for listings storage."""
from datetime import datetime
from typing import Optional
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text, ForeignKey
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class Listing(Base):
    """Main listing table."""
    __tablename__ = "listings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    url = Column(String(500), unique=True, nullable=False)
    name = Column(String(255))
    description = Column(Text)

    # Financial metrics
    asking_price = Column(Float)
    ttm_revenue = Column(Float)
    ttm_profit = Column(Float)
    profit_margin = Column(Float)
    multiple = Column(Float)
    monthly_revenue = Column(Float)

    # Business info
    business_type = Column(String(100))
    tech_stack = Column(String(500))
    reason_for_sale = Column(String(255))
    age_months = Column(Integer)

    # Metadata
    scraped_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    scores = relationship("Score", back_populates="listing", cascade="all, delete-orphan")
    raw_data = relationship("RawData", back_populates="listing", uselist=False, cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Listing(id={self.id}, name='{self.name}', price={self.asking_price})>"


class Score(Base):
    """Scoring results for listings."""
    __tablename__ = "scores"

    id = Column(Integer, primary_key=True, autoincrement=True)
    listing_id = Column(Integer, ForeignKey("listings.id"), nullable=False)

    # Score type: 'quick', 'moat', 'goat'
    profile_type = Column(String(50), default="quick")

    # Individual scores (0-100)
    margin_score = Column(Float)
    multiple_score = Column(Float)
    recurring_score = Column(Float)
    age_score = Column(Float)
    trend_score = Column(Float)

    # Total weighted score
    total_score = Column(Float)

    # Red flags found
    red_flags = Column(Text)  # JSON array

    scored_at = Column(DateTime, default=datetime.utcnow)

    # Relationship
    listing = relationship("Listing", back_populates="scores")

    def __repr__(self):
        return f"<Score(listing_id={self.listing_id}, total={self.total_score})>"


class RawData(Base):
    """Raw HTML storage for re-analysis."""
    __tablename__ = "raw_data"

    id = Column(Integer, primary_key=True, autoincrement=True)
    listing_id = Column(Integer, ForeignKey("listings.id"), unique=True, nullable=False)

    # Full HTML content
    html_content = Column(Text)

    # Page metadata
    page_url = Column(String(500))
    captured_at = Column(DateTime, default=datetime.utcnow)

    # Relationship
    listing = relationship("Listing", back_populates="raw_data")

    def __repr__(self):
        return f"<RawData(listing_id={self.listing_id})>"
