"""Tests for image generation module."""

import pytest
import os
import json
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
from urllib.request import Request

from src.images.generator import ImageGenerator, ImageResult


class TestImageResult:
    """Test ImageResult dataclass."""

    def test_image_result_creation(self):
        """Test creating an ImageResult."""
        result = ImageResult(
            url="https://example.com/image.jpg",
            local_path="/static/images/test.jpg",
            source="unsplash",
            keyword="hotel",
            width=1200,
            height=800,
        )

        assert result.url == "https://example.com/image.jpg"
        assert result.local_path == "/static/images/test.jpg"
        assert result.source == "unsplash"
        assert result.keyword == "hotel"
        assert result.width == 1200
        assert result.height == 800

    def test_image_result_to_dict(self):
        """Test converting ImageResult to dictionary."""
        result = ImageResult(
            url="https://example.com/image.jpg",
            local_path="/static/images/test.jpg",
            source="unsplash",
            keyword="hotel",
            width=1200,
            height=800,
        )

        data = result.to_dict()

        assert data["url"] == "https://example.com/image.jpg"
        assert data["local_path"] == "/static/images/test.jpg"
        assert data["source"] == "unsplash"
        assert data["keyword"] == "hotel"
        assert data["width"] == 1200
        assert data["height"] == 800


class TestImageGenerator:
    """Test ImageGenerator class."""

    def test_initialization_with_unsplash_key(self, tmp_path):
        """Test initialization with Unsplash access key."""
        image_dir = str(tmp_path / "images")
        generator = ImageGenerator(
            unsplash_access_key="test-key",
            image_dir=image_dir
        )

        assert generator.unsplash_access_key == "test-key"
        assert generator.image_dir == image_dir
        assert generator.request_count == 0
        assert os.path.exists(image_dir)

    def test_initialization_without_api_key(self, tmp_path):
        """Test initialization without API key."""
        image_dir = str(tmp_path / "images")
        generator = ImageGenerator(image_dir=image_dir)

        assert generator.unsplash_access_key is None
        assert generator.gemini_api_key is None
        assert os.path.exists(image_dir)

    def test_sanitize_filename(self):
        """Test filename sanitization."""
        generator = ImageGenerator(unsplash_access_key="test-key")

        # Basic keyword
        assert generator._sanitize_filename("hotel") == "hotel"

        # Keyword with spaces
        assert generator._sanitize_filename("best hotel paris") == "best_hotel_paris"

        # Keyword with special characters
        result = generator._sanitize_filename("hotel@#$%^&*()")
        assert "@" not in result
        assert "#" not in result
        assert "_" in result or "hotel" in result

        # Long keyword gets truncated
        long_keyword = "a" * 100
        result = generator._sanitize_filename(long_keyword)
        assert len(result) <= 50

    def test_generate_filename(self):
        """Test unique filename generation."""
        generator = ImageGenerator(unsplash_access_key="test-key")

        filename1 = generator._generate_filename("hotel")
        filename2 = generator._generate_filename("beach")

        # Filenames should contain different keywords
        assert filename1 != filename2

        # Both should contain the keyword
        assert "hotel" in filename1
        assert "beach" in filename2

        # Both should end with .jpg
        assert filename1.endswith(".jpg")
        assert filename2.endswith(".jpg")

        # Check filename format: keyword_timestamp_hash.jpg
        parts = filename1.rsplit(".", 1)[0].split("_")
        assert len(parts) >= 3  # keyword, date, time

    def test_rate_limit_check(self):
        """Test rate limiting logic."""
        generator = ImageGenerator(unsplash_access_key="test-key")

        # First requests should pass
        for _ in range(50):
            assert generator._check_rate_limit() is True
            generator.request_count += 1

        # Should now be rate limited
        assert generator._check_rate_limit() is False

    def test_rate_limit_reset(self):
        """Test rate limit reset after time passes."""
        generator = ImageGenerator(unsplash_access_key="test-key")

        # Hit the limit
        generator.request_count = 50

        # Should be rate limited
        assert generator._check_rate_limit() is False

        # Simulate time passing (more than an hour)
        from datetime import timedelta
        generator.last_reset_time = datetime.now() - timedelta(hours=2)

        # Should now be available again
        assert generator._check_rate_limit() is True
        assert generator.request_count == 0

    def test_get_placeholder_image(self):
        """Test placeholder image selection."""
        generator = ImageGenerator(unsplash_access_key="test-key")

        # Test specific categories
        url = generator._get_placeholder_image("best hotel")
        assert url == generator.PLACEHOLDER_IMAGES["hotel"]

        url = generator._get_placeholder_image("beach vacation")
        assert url == generator.PLACEHOLDER_IMAGES["beach"]

        url = generator._get_placeholder_image("mountain resort")
        assert url == generator.PLACEHOLDER_IMAGES["mountain"]

        url = generator._get_placeholder_image("city break")
        assert url == generator.PLACEHOLDER_IMAGES["city"]

        # Test default fallback
        url = generator._get_placeholder_image("random keyword xyz")
        assert url == generator.PLACEHOLDER_IMAGES["default"]

    @patch("src.images.generator.urlopen")
    def test_download_image_success(self, mock_urlopen, tmp_path):
        """Test successful image download."""
        # Mock successful response
        mock_response = Mock()
        mock_response.status = 200
        mock_response.read.return_value = b"fake image data"
        mock_response.__enter__ = Mock(return_value=mock_response)
        mock_response.__exit__ = Mock(return_value=False)
        mock_urlopen.return_value = mock_response

        generator = ImageGenerator(unsplash_access_key="test-key")
        local_path = str(tmp_path / "test_image.jpg")

        result = generator._download_image("https://example.com/image.jpg", local_path)

        assert result is True
        assert os.path.exists(local_path)

        # Verify file content
        with open(local_path, "rb") as f:
            content = f.read()
            assert content == b"fake image data"

    @patch("src.images.generator.urlopen")
    def test_download_image_failure(self, mock_urlopen, tmp_path):
        """Test failed image download."""
        # Mock failed response
        mock_response = Mock()
        mock_response.status = 404
        mock_response.__enter__ = Mock(return_value=mock_response)
        mock_response.__exit__ = Mock(return_value=False)
        mock_urlopen.return_value = mock_response

        generator = ImageGenerator(unsplash_access_key="test-key")
        local_path = str(tmp_path / "test_image.jpg")

        result = generator._download_image("https://example.com/image.jpg", local_path)

        assert result is False
        assert not os.path.exists(local_path)

    @patch("src.images.generator.urlopen")
    def test_search_images_success(self, mock_urlopen):
        """Test successful image search via Unsplash API."""
        # Mock API response
        mock_data = {
            "results": [
                {
                    "urls": {
                        "regular": "https://images.unsplash.com/photo-123"
                    }
                },
                {
                    "urls": {
                        "regular": "https://images.unsplash.com/photo-456"
                    }
                }
            ]
        }

        mock_response = Mock()
        mock_response.status = 200
        mock_response.read.return_value = json.dumps(mock_data).encode()
        mock_response.__enter__ = Mock(return_value=mock_response)
        mock_response.__exit__ = Mock(return_value=False)
        mock_urlopen.return_value = mock_response

        generator = ImageGenerator(unsplash_access_key="test-key")

        urls = generator.search_images("hotel", count=2)

        assert len(urls) == 2
        assert urls[0] == "https://images.unsplash.com/photo-123"
        assert urls[1] == "https://images.unsplash.com/photo-456"
        assert generator.request_count == 1

    @patch("src.images.generator.urlopen")
    def test_search_images_no_api_key(self, mock_urlopen):
        """Test search without API key returns empty list."""
        generator = ImageGenerator(unsplash_access_key=None)

        urls = generator.search_images("hotel")

        assert urls == []
        mock_urlopen.assert_not_called()

    @patch("src.images.generator.urlopen")
    def test_search_images_rate_limited(self, mock_urlopen):
        """Test search when rate limited."""
        generator = ImageGenerator(unsplash_access_key="test-key")
        generator.request_count = 50  # Hit the limit

        urls = generator.search_images("hotel")

        assert urls == []
        mock_urlopen.assert_not_called()

    @patch("src.images.generator.urlopen")
    def test_search_images_api_error(self, mock_urlopen):
        """Test search with API error."""
        mock_response = Mock()
        mock_response.status = 401
        mock_response.__enter__ = Mock(return_value=mock_response)
        mock_response.__exit__ = Mock(return_value=False)
        mock_urlopen.return_value = mock_response

        generator = ImageGenerator(unsplash_access_key="test-key")

        urls = generator.search_images("hotel")

        assert urls == []

    @patch("src.images.generator.urlopen")
    def test_search_images_network_error(self, mock_urlopen):
        """Test search with network error."""
        mock_urlopen.side_effect = Exception("Network error")

        generator = ImageGenerator(unsplash_access_key="test-key")

        urls = generator.search_images("hotel")

        assert urls == []

    def test_generate_image_validates_keyword(self):
        """Test that empty keyword raises ValueError."""
        generator = ImageGenerator(unsplash_access_key="test-key")

        with pytest.raises(ValueError, match="Keyword cannot be empty"):
            generator.generate_image("")

        with pytest.raises(ValueError, match="Keyword cannot be empty"):
            generator.generate_image("   ")

    @patch("src.images.generator.ImageGenerator._download_image")
    @patch("src.images.generator.ImageGenerator.search_images")
    def test_generate_image_with_unsplash(self, mock_search, mock_download):
        """Test image generation with Unsplash API."""
        mock_search.return_value = ["https://images.unsplash.com/photo-123"]
        mock_download.return_value = True

        generator = ImageGenerator(unsplash_access_key="test-key")

        result = generator.generate_image("hotel")

        assert isinstance(result, ImageResult)
        assert result.url == "https://images.unsplash.com/photo-123"
        assert result.source == "unsplash"
        assert result.keyword == "hotel"
        assert result.width == 1200
        assert result.height == 800
        assert result.local_path.endswith(".jpg")
        assert "hotel" in result.local_path

    @patch("src.images.generator.ImageGenerator._download_image")
    @patch("src.images.generator.ImageGenerator.search_images")
    def test_generate_image_fallback_to_placeholder(self, mock_search, mock_download):
        """Test fallback to placeholder when API fails."""
        mock_search.return_value = []  # API returns no images
        mock_download.return_value = True

        generator = ImageGenerator(unsplash_access_key="test-key")

        result = generator.generate_image("hotel")

        assert isinstance(result, ImageResult)
        assert result.source == "fallback"
        assert result.keyword == "hotel"
        # Should use hotel placeholder
        assert "hotel" in result.url or "images.unsplash.com" in result.url

    @patch("src.images.generator.ImageGenerator._download_image")
    @patch("src.images.generator.ImageGenerator.search_images")
    def test_generate_image_without_api_key(self, mock_search, mock_download):
        """Test image generation without API key uses placeholder."""
        mock_search.return_value = []
        mock_download.return_value = True

        generator = ImageGenerator(unsplash_access_key=None)

        result = generator.generate_image("beach vacation")

        assert isinstance(result, ImageResult)
        assert result.source == "fallback"
        assert result.keyword == "beach vacation"

    @patch("src.images.generator.ImageGenerator._download_image")
    @patch("src.images.generator.ImageGenerator.search_images")
    def test_generate_image_download_failure(self, mock_search, mock_download):
        """Test image generation when download fails."""
        mock_search.return_value = ["https://images.unsplash.com/photo-123"]
        mock_download.return_value = False  # Download fails

        generator = ImageGenerator(unsplash_access_key="test-key")

        result = generator.generate_image("hotel")

        assert isinstance(result, ImageResult)
        assert result.url == "https://images.unsplash.com/photo-123"
        assert result.local_path == ""  # Empty when download fails
        assert result.source == "unsplash"

    @patch("src.images.generator.ImageGenerator.generate_image")
    @patch("time.sleep")
    def test_generate_batch(self, mock_sleep, mock_generate):
        """Test batch image generation."""
        mock_generate.side_effect = [
            ImageResult(
                url="url1",
                local_path="path1",
                source="unsplash",
                keyword="hotel",
                width=1200,
                height=800,
            ),
            ImageResult(
                url="url2",
                local_path="path2",
                source="fallback",
                keyword="beach",
                width=1200,
                height=800,
            ),
        ]

        generator = ImageGenerator(unsplash_access_key="test-key")

        results = generator.generate_batch(["hotel", "beach"])

        assert len(results) == 2
        assert results[0].keyword == "hotel"
        assert results[1].keyword == "beach"

        # Verify sleep was called for delay (once after first image)
        assert mock_sleep.call_count >= 1

    @patch("src.images.generator.ImageGenerator.generate_image")
    @patch("time.sleep")
    def test_generate_batch_with_error(self, mock_sleep, mock_generate):
        """Test batch generation handles errors gracefully."""
        mock_generate.side_effect = [
            ImageResult(
                url="url1",
                local_path="path1",
                source="unsplash",
                keyword="hotel",
                width=1200,
                height=800,
            ),
            Exception("API Error"),  # Second one fails
            ImageResult(
                url="url3",
                local_path="path3",
                source="fallback",
                keyword="resort",
                width=1200,
                height=800,
            ),
        ]

        generator = ImageGenerator(unsplash_access_key="test-key")

        results = generator.generate_batch(["hotel", "beach", "resort"])

        # Should return 2 results (one failed)
        assert len(results) == 2
        assert results[0].keyword == "hotel"
        assert results[1].keyword == "resort"


@pytest.fixture
def mock_unsplash_response():
    """Fixture for mocked Unsplash API response."""
    data = {
        "results": [
            {
                "id": "photo-123",
                "urls": {
                    "regular": "https://images.unsplash.com/photo-123",
                    "full": "https://images.unsplash.com/photo-123-full",
                },
                "width": 1200,
                "height": 800,
            }
        ],
        "total": 1,
        "total_pages": 1,
    }
    return data


@pytest.fixture
def image_generator(tmp_path):
    """Fixture for ImageGenerator instance."""
    image_dir = str(tmp_path / "images")
    return ImageGenerator(
        unsplash_access_key="test-key",
        image_dir=image_dir
    )
