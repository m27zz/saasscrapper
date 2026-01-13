"""Scoring engine for SaaS evaluation."""
from typing import Optional
from dataclasses import dataclass


@dataclass
class ScoreResult:
    """Result of scoring a listing."""
    total_score: float
    margin_score: float
    multiple_score: float
    recurring_score: float
    age_score: float
    trend_score: float
    red_flags: list[str]
    grade: str  # A, B, C, D, F


class ScoringEngine:
    """Calculate scores for SaaS listings."""

    def __init__(self, config: dict):
        scoring_config = config.get("scoring", {})
        self.weights = scoring_config.get("weights", {})
        self.thresholds = scoring_config.get("thresholds", {})

    def score_margin(self, margin_pct: Optional[float]) -> tuple[float, list[str]]:
        """Score profit margin (higher = better)."""
        flags = []
        if margin_pct is None:
            return 50, ["Missing margin data"]

        min_margin = self.thresholds.get("min_margin_pct", 50)

        if margin_pct >= 80:
            score = 100
        elif margin_pct >= 70:
            score = 90
        elif margin_pct >= 60:
            score = 75
        elif margin_pct >= min_margin:
            score = 60
        elif margin_pct >= 30:
            score = 40
            flags.append(f"Low margin: {margin_pct:.1f}%")
        else:
            score = 20
            flags.append(f"Very low margin: {margin_pct:.1f}%")

        return score, flags

    def score_multiple(self, multiple: Optional[float]) -> tuple[float, list[str]]:
        """Score price multiple (lower = better value)."""
        flags = []
        if multiple is None:
            return 50, ["Missing multiple data"]

        max_multiple = self.thresholds.get("max_multiple", 4.0)

        if multiple <= 2.0:
            score = 100
        elif multiple <= 2.5:
            score = 90
        elif multiple <= 3.0:
            score = 80
        elif multiple <= max_multiple:
            score = 65
        elif multiple <= 5.0:
            score = 40
            flags.append(f"High multiple: {multiple:.1f}x")
        else:
            score = 20
            flags.append(f"Very high multiple: {multiple:.1f}x")

        return score, flags

    def score_recurring(self, recurring_pct: Optional[float]) -> tuple[float, list[str]]:
        """Score recurring revenue percentage (higher = better)."""
        flags = []
        if recurring_pct is None:
            return 50, ["Missing recurring revenue data"]

        min_recurring = self.thresholds.get("min_recurring_pct", 60)

        if recurring_pct >= 90:
            score = 100
        elif recurring_pct >= 80:
            score = 90
        elif recurring_pct >= min_recurring:
            score = 75
        elif recurring_pct >= 40:
            score = 50
            flags.append(f"Low recurring: {recurring_pct:.0f}%")
        else:
            score = 25
            flags.append(f"Very low recurring: {recurring_pct:.0f}%")

        return score, flags

    def score_age(self, age_months: Optional[int]) -> tuple[float, list[str]]:
        """Score business age (older = more stable)."""
        flags = []
        if age_months is None:
            return 50, ["Missing age data"]

        min_age = self.thresholds.get("min_age_months", 12)

        if age_months >= 48:  # 4+ years
            score = 100
        elif age_months >= 36:  # 3+ years
            score = 90
        elif age_months >= 24:  # 2+ years
            score = 80
        elif age_months >= min_age:
            score = 65
        elif age_months >= 6:
            score = 40
            flags.append(f"Young business: {age_months} months")
        else:
            score = 20
            flags.append(f"Very young: {age_months} months")

        return score, flags

    def calculate_total(
        self,
        margin_pct: Optional[float] = None,
        multiple: Optional[float] = None,
        recurring_pct: Optional[float] = None,
        age_months: Optional[int] = None,
        trend: Optional[str] = None,  # 'growing', 'stable', 'declining'
    ) -> ScoreResult:
        """Calculate total weighted score."""

        # Individual scores
        margin_score, margin_flags = self.score_margin(margin_pct)
        multiple_score, multiple_flags = self.score_multiple(multiple)
        recurring_score, recurring_flags = self.score_recurring(recurring_pct)
        age_score, age_flags = self.score_age(age_months)

        # Trend score (simplified)
        trend_score = 75  # Default
        trend_flags = []
        if trend == "growing":
            trend_score = 100
        elif trend == "declining":
            trend_score = 30
            trend_flags.append("Declining revenue trend")

        # Collect all flags
        all_flags = margin_flags + multiple_flags + recurring_flags + age_flags + trend_flags

        # Weighted total
        weights = self.weights
        total = (
            margin_score * weights.get("profit_margin", 25) / 100 +
            multiple_score * weights.get("multiple", 25) / 100 +
            recurring_score * weights.get("recurring_revenue", 20) / 100 +
            age_score * weights.get("age_months", 15) / 100 +
            trend_score * weights.get("revenue_trend", 15) / 100
        )

        # Grade
        if total >= 85:
            grade = "A"
        elif total >= 70:
            grade = "B"
        elif total >= 55:
            grade = "C"
        elif total >= 40:
            grade = "D"
        else:
            grade = "F"

        return ScoreResult(
            total_score=round(total, 1),
            margin_score=margin_score,
            multiple_score=multiple_score,
            recurring_score=recurring_score,
            age_score=age_score,
            trend_score=trend_score,
            red_flags=all_flags,
            grade=grade,
        )
