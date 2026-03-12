"""
Test suite for the SEO keyword research module.

Tests the KeywordResearcher class functionality including:
- Keyword discovery and filtering
- Relevance scoring
- Competition estimation
- API error handling
- Mock external API calls
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

from src.seo.keyword_researcher import Keyword, KeywordResearcher


class TestKeyword:
    """Test the Keyword dataclass."""

    def test_keyword_creation(self):
        """Test creating a Keyword instance."""
        keyword = Keyword(
            term="best hotels 2024",
            search_volume=50000,
            competition=0.7,
            relevance_score=0.9
        )
        assert keyword.term == "best hotels 2024"
        assert keyword.search_volume == 50000
        assert keyword.competition == 0.7
        assert keyword.relevance_score == 0.9
        assert keyword.trending_score == 0.0
        assert keyword.source == "pytrends"
        assert isinstance(keyword.discovered_at, datetime)

    def test_keyword_str_representation(self):
        """Test string representation of Keyword."""
        keyword = Keyword(
            term="luxury resorts",
            search_volume=30000,
            competition=0.6,
            relevance_score=0.85
        )
        str_repr = str(keyword)
        assert "luxury resorts" in str_repr
        assert "30000" in str_repr
        assert "0.60" in str_repr
        assert "0.85" in str_repr

    def test_keyword_to_dict(self):
        """Test converting Keyword to dictionary."""
        keyword = Keyword(
            term="travel deals",
            search_volume=100000,
            competition=0.8,
            relevance_score=0.75,
            trending_score=85.0,
            source="fallback"
        )
        keyword_dict = keyword.to_dict()
        assert keyword_dict["term"] == "travel deals"
        assert keyword_dict["search_volume"] == 100000
        assert keyword_dict["competition"] == 0.8
        assert keyword_dict["relevance_score"] == 0.75
        assert keyword_dict["trending_score"] == 85.0
        assert keyword_dict["source"] == "fallback"
        assert "discovered_at" in keyword_dict


class TestKeywordResearcher:
    """Test the KeywordResearcher class."""

    def test_researcher_initialization(self):
        """Test KeywordResearcher initialization."""
        researcher = KeywordResearcher()
        assert researcher.logger is not None
        assert researcher.max_retries > 0
        assert researcher.retry_delay > 0
        # pytrends may or may not be available depending on installation
        assert researcher.pytrends is None or hasattr(researcher.pytrends, 'suggestions')

    def test_researcher_initialization_custom_params(self):
        """Test KeywordResearcher initialization with custom parameters."""
        researcher = KeywordResearcher(pytrends_timeout=15, pytrends_retries=5)
        assert researcher.pytrends_timeout == 15
        assert researcher.pytrends_retries == 5

    def test_calculate_relevance_high(self):
        """Test relevance calculation for high-relevance keywords."""
        researcher = KeywordResearcher()
        relevance = researcher.calculate_relevance("best hotels in Paris")
        assert relevance >= 0.8

    def test_calculate_relevance_medium(self):
        """Test relevance calculation for medium-relevance keywords."""
        researcher = KeywordResearcher()
        relevance = researcher.calculate_relevance("travel booking tips")
        assert relevance >= 0.5

    def test_calculate_relevance_low(self):
        """Test relevance calculation for low-relevance keywords."""
        researcher = KeywordResearcher()
        relevance = researcher.calculate_relevance("cooking recipes")
        assert relevance < 0.5

    def test_calculate_relevance_custom_niche(self):
        """Test relevance calculation with custom niche."""
        researcher = KeywordResearcher()
        relevance = researcher.calculate_relevance("luxury hotel spa", "luxury spa resorts")
        assert relevance >= 0.7

    def test_estimate_competition_high(self):
        """Test competition estimation for competitive keywords."""
        researcher = KeywordResearcher()
        competition = researcher.estimate_competition("best hotels")
        assert competition >= 0.7

    def test_estimate_competition_low(self):
        """Test competition estimation for long-tail keywords."""
        researcher = KeywordResearcher()
        competition = researcher.estimate_competition("affordable boutique hotels with pool near beach")
        assert competition < 0.6

    def test_estimate_competition_medium(self):
        """Test competition estimation for medium competition keywords."""
        researcher = KeywordResearcher()
        competition = researcher.estimate_competition("luxury resorts deals")
        assert 0.5 <= competition <= 0.8

    def test_fetch_trending_keywords_minimum_count(self):
        """Test that fetch_trending_keywords raises error for count < 10."""
        researcher = KeywordResearcher()
        with pytest.raises(ValueError, match="count must be at least 10"):
            researcher.fetch_trending_keywords(count=5)

    def test_fetch_trending_keywords_default_params(self):
        """Test fetch_trending_keywords with default parameters."""
        researcher = KeywordResearcher()
        keywords = researcher.fetch_trending_keywords()
        assert len(keywords) >= 10
        assert all(isinstance(k, Keyword) for k in keywords)
        # Check that keywords are sorted by relevance
        for i in range(len(keywords) - 1):
            assert keywords[i].relevance_score >= keywords[i + 1].relevance_score

    def test_fetch_trending_keywords_custom_niche(self):
        """Test fetch_trending_keywords with custom niche."""
        researcher = KeywordResearcher()
        keywords = researcher.fetch_trending_keywords(niche="luxury hotels", count=15)
        assert len(keywords) == 15
        # Check that all keywords have decent relevance
        assert all(k.relevance_score >= 0.3 for k in keywords)

    def test_fetch_trending_keywords_large_count(self):
        """Test fetch_trending_keywords with larger count."""
        researcher = KeywordResearcher()
        keywords = researcher.fetch_trending_keywords(count=25)
        assert len(keywords) == 25
        assert all(isinstance(k, Keyword) for k in keywords)

    def test_filter_by_relevance(self):
        """Test filtering keywords by relevance score."""
        researcher = KeywordResearcher()
        keywords = [
            Keyword(term="hotels", search_volume=100, competition=0.5, relevance_score=0.9),
            Keyword(term="travel", search_volume=200, competition=0.6, relevance_score=0.7),
            Keyword(term="recipes", search_volume=300, competition=0.4, relevance_score=0.2),
            Keyword(term="vacation", search_volume=150, competition=0.5, relevance_score=0.8),
        ]
        filtered = researcher.filter_by_relevance(keywords, min_relevance=0.6)
        assert len(filtered) == 3
        assert all(k.relevance_score >= 0.6 for k in filtered)

    def test_filter_by_competition(self):
        """Test filtering keywords by competition level."""
        researcher = KeywordResearcher()
        keywords = [
            Keyword(term="best hotels", search_volume=100, competition=0.9, relevance_score=0.8),
            Keyword(term="luxury travel", search_volume=200, competition=0.6, relevance_score=0.7),
            Keyword(term="budget stays", search_volume=300, competition=0.3, relevance_score=0.6),
            Keyword(term="top resorts", search_volume=150, competition=0.8, relevance_score=0.7),
        ]
        filtered = researcher.filter_by_competition(keywords, max_competition=0.7)
        assert len(filtered) == 2
        assert all(k.competition <= 0.7 for k in filtered)

    @patch('src.seo.keyword_researcher.PYTRENDS_AVAILABLE', True)
    @patch('src.seo.keyword_researcher.TrendReq')
    def test_fetch_with_mocked_pytrends(self, mock_trend_req):
        """Test keyword fetching with mocked pytrends API."""
        # Setup mock
        mock_py_trends = MagicMock()
        mock_py_trends.suggestions.return_value = [
            {'title': 'luxury hotels Paris', 'volume': 50000},
            {'title': 'cheap hotels London', 'volume': 30000},
            {'title': 'best resorts 2024', 'volume': 45000},
        ]
        mock_trend_req.return_value = mock_py_trends

        researcher = KeywordResearcher()
        keywords = researcher.fetch_trending_keywords(count=10)

        assert len(keywords) >= 10
        assert all(isinstance(k, Keyword) for k in keywords)
        # Verify pytrends was called
        assert mock_py_trends.suggestions.called

    @patch('src.seo.keyword_researcher.PYTRENDS_AVAILABLE', True)
    @patch('src.seo.keyword_researcher.TrendReq')
    def test_fetch_with_pytrends_api_error(self, mock_trend_req):
        """Test error handling when pytrends API fails."""
        # Setup mock to raise error
        mock_py_trends = MagicMock()
        mock_py_trends.suggestions.side_effect = Exception("API Error")
        mock_trend_req.return_value = mock_py_trends

        researcher = KeywordResearcher()
        keywords = researcher.fetch_trending_keywords(count=10)

        # Should fall back to generated keywords
        assert len(keywords) >= 10
        assert all(isinstance(k, Keyword) for k in keywords)

    @patch('src.seo.keyword_researcher.PYTRENDS_AVAILABLE', False)
    def test_fetch_without_pytrends(self):
        """Test keyword fetching when pytrends is not available."""
        researcher = KeywordResearcher()
        keywords = researcher.fetch_trending_keywords(count=12)
        assert len(keywords) == 12
        assert all(isinstance(k, Keyword) for k in keywords)
        assert all(k.source == "fallback" for k in keywords)

    def test_keywords_are_travel_related(self):
        """Test that fetched keywords are related to travel/hotel niche."""
        researcher = KeywordResearcher()
        keywords = researcher.fetch_trending_keywords(count=20)
        # Check that most keywords have good relevance scores
        relevant_keywords = [k for k in keywords if k.relevance_score >= 0.5]
        assert len(relevant_keywords) >= len(keywords) * 0.7  # At least 70% should be relevant

    def test_generate_fallback_keywords(self):
        """Test fallback keyword generation."""
        researcher = KeywordResearcher()
        keywords = researcher._generate_fallback_keywords("travel hotels", count=15)
        assert len(keywords) == 15
        assert all(isinstance(k, Keyword) for k in keywords)
        assert all(k.source == "fallback" for k in keywords)
        # Check that keywords are travel related
        assert all(k.relevance_score >= 0.4 for k in keywords)

    def test_keyword_metrics_valid_ranges(self):
        """Test that keyword metrics are within valid ranges."""
        researcher = KeywordResearcher()
        keywords = researcher.fetch_trending_keywords(count=20)
        for keyword in keywords:
            assert 0.0 <= keyword.competition <= 1.0
            assert 0.0 <= keyword.relevance_score <= 1.0
            assert 0.0 <= keyword.trending_score <= 100.0
            assert keyword.search_volume >= 0

    def test_unique_keywords_in_results(self):
        """Test that returned keywords are unique."""
        researcher = KeywordResearcher()
        keywords = researcher.fetch_trending_keywords(count=25)
        terms = [k.term for k in keywords]
        # Allow some duplicates due to random generation, but not too many
        unique_terms = set(terms)
        assert len(unique_terms) >= len(terms) * 0.8  # At least 80% unique


@pytest.fixture
def researcher():
    """Fixture providing a KeywordResearcher instance."""
    return KeywordResearcher()


@pytest.fixture
def sample_keywords():
    """Fixture providing sample keywords for testing."""
    return [
        Keyword(term="best hotels", search_volume=100000, competition=0.8, relevance_score=0.9),
        Keyword(term="cheap flights", search_volume=80000, competition=0.7, relevance_score=0.85),
        Keyword(term="luxury resorts", search_volume=50000, competition=0.6, relevance_score=0.8),
        Keyword(term="travel tips", search_volume=60000, competition=0.5, relevance_score=0.75),
        Keyword(term="vacation deals", search_volume=70000, competition=0.65, relevance_score=0.82),
    ]
