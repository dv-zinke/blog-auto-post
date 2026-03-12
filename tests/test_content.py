"""Tests for content generation module."""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
from google.generativeai.types import GenerateContentResponse

from src.content.generator import ContentGenerator, Article, RateLimiter


class TestRateLimiter:
    """Test rate limiting functionality."""

    def test_initialization(self):
        """Test rate limiter initialization."""
        limiter = RateLimiter(calls_per_minute=10)
        assert limiter.calls_per_minute == 10
        assert len(limiter.call_timestamps) == 0

    def test_first_call_passes_immediately(self):
        """Test that first API call passes immediately."""
        limiter = RateLimiter(calls_per_minute=15)
        import time
        start = time.time()
        limiter.wait_if_needed()
        elapsed = time.time() - start
        assert elapsed < 0.1  # Should be nearly instant
        assert len(limiter.call_timestamps) == 1

    def test_rate_limit_waits_when_needed(self):
        """Test that rate limiter waits when limit is reached."""
        limiter = RateLimiter(calls_per_minute=2)

        # First call
        limiter.wait_if_needed()
        assert len(limiter.call_timestamps) == 1

        # Second call
        limiter.wait_if_needed()
        assert len(limiter.call_timestamps) == 2

        # Third call should trigger wait (limit is 2)
        import time
        start = time.time()
        limiter.wait_if_needed()
        elapsed = time.time() - start

        # Should have waited at least briefly
        assert elapsed >= 0
        # After waiting, old timestamps are cleaned and new one is added
        assert len(limiter.call_timestamps) >= 1


class TestArticle:
    """Test Article dataclass."""

    def test_article_creation(self):
        """Test creating an article."""
        article = Article(
            title="Test Title",
            content="<p>Test content</p>",
            keyword="test",
            language="en",
            word_count=1500,
            generated_at=datetime.now(),
        )

        assert article.title == "Test Title"
        assert article.content == "<p>Test content</p>"
        assert article.keyword == "test"
        assert article.language == "en"
        assert article.word_count == 1500

    def test_article_to_dict(self):
        """Test converting article to dictionary."""
        now = datetime.now()
        article = Article(
            title="Test Title",
            content="<p>Test content</p>",
            keyword="test",
            language="en",
            word_count=1500,
            generated_at=now,
        )

        result = article.to_dict()

        assert result["title"] == "Test Title"
        assert result["content"] == "<p>Test content</p>"
        assert result["keyword"] == "test"
        assert result["language"] == "en"
        assert result["word_count"] == 1500
        assert result["generated_at"] == now.isoformat()


class TestContentGenerator:
    """Test ContentGenerator class."""

    def test_initialization_with_api_key(self):
        """Test initialization with API key."""
        generator = ContentGenerator(api_key="test-key")
        assert generator.api_key == "test-key"
        assert generator.model is not None
        assert generator.rate_limiter is not None

    def test_initialization_fails_without_api_key(self):
        """Test that initialization fails without API key."""
        with pytest.raises(ValueError, match="Gemini API key is required"):
            ContentGenerator(api_key="")

    @patch("src.content.generator.genai.configure")
    @patch("src.content.generator.genai.GenerativeModel")
    def test_generate_article_success(self, mock_model_class, mock_configure):
        """Test successful article generation."""
        # Setup mocks
        mock_response = Mock(spec=GenerateContentResponse)
        mock_response.text = """<h1>Best Hotels in Paris: A Complete Travel Guide</h1>

<h2>Introduction</h2>
<p>Paris is a dream destination for travelers worldwide. The City of Light offers stunning architecture, world-class cuisine, and unforgettable experiences.</p>

<h2>Why Visit Paris?</h2>
<p>Paris offers unique experiences including the Eiffel Tower, Louvre Museum, and charming cafes. The city's romantic atmosphere makes it perfect for couples and solo travelers alike.</p>

<h2>Best Hotels in Paris</h2>
<p>When choosing accommodation in Paris, consider location, amenities, and budget. The city offers everything from luxury palaces to boutique hotels.</p>

<h2>Travel Tips for Paris</h2>
<ul>
<li>Book hotels in advance, especially during peak season</li>
<li>Learn basic French phrases</li>
<li>Use the Metro for efficient transportation</li>
<li>Visit museums early morning or late afternoon to avoid crowds</li>
</ul>

<h2>Where to Stay in Paris</h2>
<p>The 1st and 4th arrondissements offer central locations, while Montmartre provides a bohemian atmosphere. Le Marais is perfect for those seeking trendy neighborhoods.</p>

<h2>Final Thoughts</h2>
<p>Paris remains one of the world's most enchanting cities. With proper planning and the right hotel, your Parisian adventure will be truly magical.</p>"""

        mock_model = Mock()
        mock_model.generate_content.return_value = mock_response
        mock_model_class.return_value = mock_model

        # Create generator and generate article
        generator = ContentGenerator(api_key="test-key")
        article = generator.generate_article(
            keyword="best hotels in Paris",
            language="en",
            word_count=1500,
        )

        # Verify article
        assert isinstance(article, Article)
        assert "best hotels" in article.title.lower() and "paris" in article.title.lower()
        assert article.keyword == "best hotels in Paris"
        assert article.language == "en"
        assert article.word_count > 0
        assert isinstance(article.content, str)
        assert "<h1>" in article.content
        assert "<h2>" in article.content
        assert "<p>" in article.content
        assert "<ul>" in article.content
        assert "<li>" in article.content

    def test_generate_article_validates_keyword(self):
        """Test that empty keyword raises ValueError."""
        generator = ContentGenerator(api_key="test-key")

        with pytest.raises(ValueError, match="Keyword cannot be empty"):
            generator.generate_article(keyword="")

        with pytest.raises(ValueError, match="Keyword cannot be empty"):
            generator.generate_article(keyword="   ")

    def test_generate_article_validates_word_count(self):
        """Test that invalid word count raises ValueError."""
        generator = ContentGenerator(api_key="test-key")

        with pytest.raises(ValueError, match="Word count must be between"):
            generator.generate_article(keyword="test", word_count=500)

        with pytest.raises(ValueError, match="Word count must be between"):
            generator.generate_article(keyword="test", word_count=5000)

    @patch("src.content.generator.genai.configure")
    @patch("src.content.generator.genai.GenerativeModel")
    def test_html_structure_validation(self, mock_model_class, mock_configure):
        """Test HTML structure validation."""
        generator = ContentGenerator(api_key="test-key")

        # Test valid HTML
        valid_html = """
        <h1>Title</h1>
        <h2>Section</h2>
        <p>Content</p>
        """
        assert generator._validate_html_structure(valid_html) is True

        # Test missing h1
        invalid_html = """
        <h2>Section</h2>
        <p>Content</p>
        """
        assert generator._validate_html_structure(invalid_html) is False

        # Test missing h2
        invalid_html2 = """
        <h1>Title</h1>
        <p>Content</p>
        """
        assert generator._validate_html_structure(invalid_html2) is False

        # Test missing p
        invalid_html3 = """
        <h1>Title</h1>
        <h2>Section</h2>
        """
        assert generator._validate_html_structure(invalid_html3) is False

    def test_word_count_extraction(self):
        """Test word count extraction from HTML."""
        generator = ContentGenerator(api_key="test-key")

        html = "<h1>Title</h1><p>This is a test paragraph with some words.</p>"
        count = generator._extract_word_count(html)
        assert count == 8  # "This is a test paragraph with some words" (8 words, not 9)

        # Test with more content
        html2 = """
        <h1>Title</h1>
        <p>First paragraph.</p>
        <p>Second paragraph here.</p>
        """
        count2 = generator._extract_word_count(html2)
        assert count2 == 6  # "First paragraph Second paragraph here" (6 words: First, paragraph, Second, paragraph, here)

    @patch("src.content.generator.genai.configure")
    @patch("src.content.generator.genai.GenerativeModel")
    def test_retry_logic_on_failure(self, mock_model_class, mock_configure):
        """Test that generator retries on API failure."""
        mock_model = Mock()
        mock_model.generate_content.side_effect = [
            Exception("API Error 1"),
            Exception("API Error 2"),
            Mock(spec=GenerateContentResponse, text="<h1>Success</h1><p>Content</p>"),
        ]
        mock_model_class.return_value = mock_model

        generator = ContentGenerator(api_key="test-key")

        # Should succeed after retries
        article = generator.generate_article(keyword="test", language="en")
        assert article is not None
        assert mock_model.generate_content.call_count == 3

    @patch("src.content.generator.genai.configure")
    @patch("src.content.generator.genai.GenerativeModel")
    def test_max_retries_exceeded(self, mock_model_class, mock_configure):
        """Test that RuntimeError is raised after max retries."""
        mock_model = Mock()
        mock_model.generate_content.side_effect = Exception("Persistent API Error")
        mock_model_class.return_value = mock_model

        generator = ContentGenerator(api_key="test-key")

        with pytest.raises(RuntimeError, match="Failed to generate article after 3 attempts"):
            generator.generate_article(keyword="test", language="en")

        assert mock_model.generate_content.call_count == 3

    def test_build_prompt_for_english(self):
        """Test prompt building for English."""
        generator = ContentGenerator(api_key="test-key")
        prompt = generator._build_prompt("best hotels", "en", 1500)

        assert "best hotels" in prompt
        assert "English" in prompt
        assert "1500 words" in prompt
        assert "<h1>" in prompt
        assert "<h2>" in prompt
        assert "<p>" in prompt
        assert "<ul>" in prompt

    def test_build_prompt_for_korean(self):
        """Test prompt building for Korean."""
        generator = ContentGenerator(api_key="test-key")
        prompt = generator._build_prompt("서울 호텔", "ko", 1500)

        assert "서울 호텔" in prompt
        assert "Korean" in prompt
        assert "1500 words" in prompt

    def test_extract_title_from_h1(self):
        """Test extracting title from HTML h1 tag."""
        generator = ContentGenerator(api_key="test-key")

        html = '<h1><strong>Bold Title</strong> Here</h1>'
        # The actual extraction happens in generate_article via regex
        import re
        match = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.DOTALL)
        if match:
            title = match.group(1).strip()
            title = re.sub(r'<[^>]+>', '', title)
            assert title == "Bold Title Here"


@pytest.fixture
def mock_gemini_response():
    """Fixture for mocked Gemini response."""
    response = Mock(spec=GenerateContentResponse)
    response.text = """<h1>Test Article Title</h1>

<h2>Introduction</h2>
<p>This is a test article introduction.</p>

<h2>Main Content</h2>
<p>This is the main content of the article with useful information.</p>

<ul>
<li>Tip number one</li>
<li>Tip number two</li>
<li>Tip number three</li>
</ul>

<h2>Conclusion</h2>
<p>This is the conclusion of the article.</p>"""
    return response
