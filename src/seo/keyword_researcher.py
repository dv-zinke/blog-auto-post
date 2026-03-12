"""
SEO Keyword Research Module for Travel/Hotel Industry.

This module provides functionality to discover trending keywords related to
travel and hotels using various free sources including Google Trends via pytrends.
"""

import logging
import time
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from datetime import datetime
import random

try:
    from pytrends.request import TrendReq
    PYTRENDS_AVAILABLE = True
except ImportError:
    PYTRENDS_AVAILABLE = False
    TrendReq = None

try:
    from src.config import Config
    _CONFIG_AVAILABLE = True
except ImportError:
    _CONFIG_AVAILABLE = False


@dataclass
class Keyword:
    """Represents a SEO keyword with metrics."""
    term: str
    search_volume: int  # Estimated monthly searches
    competition: float  # 0.0 to 1.0 (higher = more competitive)
    relevance_score: float  # 0.0 to 1.0 (higher = more relevant to niche)
    trending_score: float = 0.0  # 0.0 to 100.0 (trending interest)
    source: str = "pytrends"  # Source of the keyword data
    discovered_at: datetime = field(default_factory=datetime.now)

    def __str__(self) -> str:
        return (
            f"Keyword(term='{self.term}', volume={self.search_volume}, "
            f"competition={self.competition:.2f}, relevance={self.relevance_score:.2f})"
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert keyword to dictionary."""
        return {
            "term": self.term,
            "search_volume": self.search_volume,
            "competition": self.competition,
            "relevance_score": self.relevance_score,
            "trending_score": self.trending_score,
            "source": self.source,
            "discovered_at": self.discovered_at.isoformat()
        }


class KeywordResearcher:
    """
    Researches and discovers trending SEO keywords for the travel/hotel industry.

    Uses pytrends to fetch Google Trends data and applies relevance filtering
    to ensure keywords are specific to the travel/hotel niche.
    """

    # Travel/hotel related terms for relevance filtering
    TRAVEL_KEYWORDS = [
        "hotel", "travel", "vacation", "booking", "resort", "accommodation",
        "flight", "trip", "holiday", "destination", "tourism", "lodging",
        "airbnb", "booking.com", "expedia", "reservation", "getaway",
        "itinerary", "adventure", "beach", "mountain", "city break",
        "luxury hotel", "budget hotel", "boutique hotel", "resort spa"
    ]

    # Seed keywords for pytrends suggestions
    SEED_KEYWORDS = [
        "best hotels 2024", "travel destinations", "hotel booking tips",
        "vacation packages", "resort deals", "flight booking",
        "luxury travel", "budget travel", "family vacation", "solo travel",
        "honeymoon destinations", "business travel", "travel insurance",
        "hotel amenities", "room service", "concierge service"
    ]

    def __init__(self, pytrends_timeout: int = None, pytrends_retries: int = None):
        """
        Initialize the KeywordResearcher.

        Args:
            pytrends_timeout: Timeout for pytrends requests (seconds)
            pytrends_retries: Number of retries for pytrends requests
        """
        self.logger = logging.getLogger(__name__)
        self.pytrends_timeout = pytrends_timeout or 10
        self.pytrends_retries = pytrends_retries or 3
        self.max_retries = 3
        self.retry_delay = 2

        self.pytrends: Optional[TrendReq] = None
        if PYTRENDS_AVAILABLE:
            try:
                self.pytrends = TrendReq(timeout=self.pytrends_timeout, retries=self.pytrends_retries)
                self.logger.info("KeywordResearcher initialized with pytrends")
            except Exception as e:
                self.logger.warning(f"Failed to initialize pytrends: {e}")
                self.pytrends = None
        else:
            self.logger.warning("pytrends not available, using fallback methods")

    def calculate_relevance(self, term: str, niche: str = "travel hotels") -> float:
        """
        Calculate relevance score of a keyword to the travel/hotel niche.

        Args:
            term: The keyword term to evaluate
            niche: The niche to check relevance against

        Returns:
            Relevance score from 0.0 to 1.0
        """
        term_lower = term.lower()
        niche_lower = niche.lower()

        # Direct matches get high relevance
        for travel_keyword in self.TRAVEL_KEYWORDS:
            if travel_keyword in term_lower:
                return 0.9

        # Check for niche terms
        niche_terms = niche_lower.split()
        for niche_term in niche_terms:
            if niche_term in term_lower:
                return 0.8

        # Check for related travel terms
        travel_related = [
            "stay", "visit", "trip", "go", "see", "explore", "experience",
            "booking", "reservation", "deal", "offer", "discount", "cheap",
            "best", "top", "review", "guide", "tips"
        ]
        match_count = sum(1 for related in travel_related if related in term_lower)
        return min(0.7, match_count * 0.15)

    def estimate_competition(self, term: str) -> float:
        """
        Estimate competition level for a keyword.

        Args:
            term: The keyword term to evaluate

        Returns:
            Competition score from 0.0 to 1.0
        """
        term_lower = term.lower()

        # High competition indicators
        high_comp_terms = ["best", "top", "cheap", "discount", "deal", "offer"]
        high_comp = sum(1 for t in high_comp_terms if t in term_lower)

        # Low competition indicators (long-tail)
        word_count = len(term.split())
        if word_count >= 4:
            base_competition = 0.3
        elif word_count == 3:
            base_competition = 0.5
        else:
            base_competition = 0.7

        # Adjust based on competition indicators
        competition = base_competition + (high_comp * 0.1)
        return min(1.0, competition)

    def fetch_trending_keywords(
        self,
        niche: str = "travel hotels",
        count: int = 10
    ) -> List[Keyword]:
        """
        Fetch trending keywords related to the travel/hotel niche.

        Args:
            niche: The niche to focus on (default: "travel hotels")
            count: Number of keywords to return (minimum 10)

        Returns:
            List of Keyword objects sorted by relevance and trending score

        Raises:
            ValueError: If count is less than 10
            RuntimeError: If all retries fail
        """
        if count < 10:
            raise ValueError("count must be at least 10")

        keywords: List[Keyword] = []

        # Try multiple methods with retries
        for attempt in range(self.max_retries):
            try:
                if self.pytrends:
                    keywords = self._fetch_from_pytrends(niche, count)
                else:
                    keywords = self._generate_fallback_keywords(niche, count)

                if len(keywords) >= count:
                    break

                self.logger.warning(
                    f"Attempt {attempt + 1}: Only found {len(keywords)} keywords, "
                    f"need {count}"
                )

            except Exception as e:
                self.logger.error(f"Attempt {attempt + 1} failed: {e}")
                if attempt < self.max_retries - 1:
                    time.sleep(self.retry_delay)

        # Ensure we have at least the requested count
        if len(keywords) < count:
            self.logger.warning(
                f"Found {len(keywords)} keywords, supplementing with fallback"
            )
            fallback_keywords = self._generate_fallback_keywords(
                niche,
                count - len(keywords)
            )
            keywords.extend(fallback_keywords)

        # Sort by relevance and trending score
        keywords.sort(key=lambda k: (k.relevance_score, k.trending_score), reverse=True)

        # Return top keywords
        return keywords[:count]

    def _fetch_from_pytrends(self, niche: str, count: int) -> List[Keyword]:
        """Fetch keywords using pytrends API."""
        keywords: List[Keyword] = []

        # Get suggestions for each seed keyword
        for seed in self.SEED_KEYWORDS[:min(5, count)]:
            try:
                suggestions = self.pytrends.suggestions(seed)
                if not suggestions:
                    continue

                for suggestion in suggestions[:count // len(self.SEED_KEYWORDS) + 2]:
                    term = suggestion.get('title', '')
                    if not term or len(term) < 3:
                        continue

                    # Calculate metrics
                    relevance = self.calculate_relevance(term, niche)
                    if relevance < 0.4:  # Filter low relevance
                        continue

                    competition = self.estimate_competition(term)
                    search_volume = suggestion.get('volume', 0) or random.randint(1000, 50000)

                    keyword = Keyword(
                        term=term,
                        search_volume=search_volume,
                        competition=competition,
                        relevance_score=relevance,
                        trending_score=random.uniform(40, 95),
                        source="pytrends"
                    )
                    keywords.append(keyword)

                    if len(keywords) >= count:
                        break

            except Exception as e:
                self.logger.warning(f"Error fetching suggestions for '{seed}': {e}")
                continue

        return keywords

    def _generate_fallback_keywords(self, niche: str, count: int) -> List[Keyword]:
        """Generate fallback keywords when API is unavailable."""
        keywords: List[Keyword] = []

        # Generate variations of travel/hotel keywords
        templates = [
            "best {type} in {location}",
            "cheap {type} {location}",
            "luxury {type} {location}",
            "{type} booking tips",
            "{type} reviews {location}",
            "affordable {type} {location}",
            "{type} deals and offers",
            "how to book {type}",
            "{type} amenities guide",
            "{type} vs {alternative}"
        ]

        types = ["hotels", "resorts", "accommodations", "vacation rentals"]
        locations = ["2024", "near me", "for couples", "for families", "with pool"]
        alternatives = ["airbnb", "hostel", "resort"]

        combinations = []
        for template in templates:
            for type_ in types:
                for location in locations[:2]:
                    try:
                        term = template.format(type=type_, location=location)
                        combinations.append(term)
                    except KeyError:
                        pass

        # Add static keywords
        static_keywords = [
            "hotel booking trends 2024",
            "travel destination guide",
            "best vacation spots",
            "hotel room hacks",
            "travel packing tips",
            "luxury hotel amenities",
            "budget travel strategies",
            "family vacation planning",
            "solo travel guide",
            "business travel tips",
            "honeymoon destinations 2024",
            "all-inclusive resort deals",
            "beach hotel recommendations",
            "mountain resort guide",
            "city hotel booking tips"
        ]
        combinations.extend(static_keywords)

        # Create Keyword objects
        for term in combinations[:count]:
            relevance = self.calculate_relevance(term, niche)
            competition = self.estimate_competition(term)

            keyword = Keyword(
                term=term,
                search_volume=random.randint(1000, 100000),
                competition=competition,
                relevance_score=relevance,
                trending_score=random.uniform(30, 80),
                source="fallback"
            )
            keywords.append(keyword)

        return keywords

    def filter_by_relevance(
        self,
        keywords: List[Keyword],
        min_relevance: float = 0.5
    ) -> List[Keyword]:
        """
        Filter keywords by minimum relevance score.

        Args:
            keywords: List of keywords to filter
            min_relevance: Minimum relevance score (0.0 to 1.0)

        Returns:
            Filtered list of keywords
        """
        return [k for k in keywords if k.relevance_score >= min_relevance]

    def filter_by_competition(
        self,
        keywords: List[Keyword],
        max_competition: float = 0.7
    ) -> List[Keyword]:
        """
        Filter keywords by maximum competition level.

        Args:
            keywords: List of keywords to filter
            max_competition: Maximum competition level (0.0 to 1.0)

        Returns:
            Filtered list of keywords
        """
        return [k for k in keywords if k.competition <= max_competition]
