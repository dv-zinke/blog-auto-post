"""
Test suite for the Blogger publisher module.

Tests the BloggerPublisher class functionality including:
- OAuth2 token refresh
- Post publishing to Blogger API
- Error handling and retry logic
- Image embedding
- Label/SEO tag handling
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta
from requests.exceptions import RequestException

from src.publisher.blogger import BloggerPublisher, PublishResult


class TestPublishResult:
    """Test the PublishResult dataclass."""

    def test_publish_result_success(self):
        """Test PublishResult for successful publish."""
        result = PublishResult(
            url="https://blog.example.com/post/123",
            post_id="123",
            title="Test Post",
            published_at=datetime.now(),
            success=True,
            error_message=None,
        )
        assert result.success is True
        assert result.url == "https://blog.example.com/post/123"
        assert result.post_id == "123"
        assert result.error_message is None

    def test_publish_result_failure(self):
        """Test PublishResult for failed publish."""
        result = PublishResult(
            url=None,
            post_id=None,
            title="Test Post",
            published_at=None,
            success=False,
            error_message="API error occurred",
        )
        assert result.success is False
        assert result.url is None
        assert result.error_message == "API error occurred"

    def test_publish_result_to_dict(self):
        """Test converting PublishResult to dictionary."""
        published_at = datetime.now()
        result = PublishResult(
            url="https://blog.example.com/post/123",
            post_id="123",
            title="Test Post",
            published_at=published_at,
            success=True,
            error_message=None,
        )
        result_dict = result.to_dict()
        assert result_dict["url"] == "https://blog.example.com/post/123"
        assert result_dict["post_id"] == "123"
        assert result_dict["title"] == "Test Post"
        assert result_dict["success"] is True
        assert result_dict["published_at"] == published_at.isoformat()


class TestBloggerPublisher:
    """Test the BloggerPublisher class."""

    def test_publisher_initialization(self):
        """Test BloggerPublisher initialization."""
        publisher = BloggerPublisher(
            client_id="test_client_id",
            client_secret="test_client_secret",
            refresh_token="test_refresh_token",
            blog_id="123456789",
        )
        assert publisher.client_id == "test_client_id"
        assert publisher.client_secret == "test_client_secret"
        assert publisher.refresh_token == "test_refresh_token"
        assert publisher.blog_id == "123456789"
        assert publisher.access_token is None

    def test_publisher_initialization_missing_credentials(self):
        """Test that initialization fails with missing credentials."""
        with pytest.raises(ValueError, match="client_id.*required"):
            BloggerPublisher(
                client_id="",
                client_secret="test_secret",
                refresh_token="test_token",
                blog_id="123",
            )

        with pytest.raises(ValueError, match="client_id.*required"):
            BloggerPublisher(
                client_id=None,
                client_secret="test_secret",
                refresh_token="test_token",
                blog_id="123",
            )

    @patch("src.publisher.blogger.requests.post")
    def test_refresh_access_token_success(self, mock_post):
        """Test successful OAuth2 token refresh."""
        mock_response = Mock()
        mock_response.json.return_value = {
            "access_token": "new_access_token",
            "expires_in": 3600,
        }
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response

        publisher = BloggerPublisher(
            client_id="test_id",
            client_secret="test_secret",
            refresh_token="test_token",
            blog_id="123",
        )

        token = publisher._refresh_access_token()
        assert token == "new_access_token"
        assert publisher.access_token == "new_access_token"
        assert publisher.token_expiry is not None

    @patch("src.publisher.blogger.requests.post")
    def test_refresh_access_token_failure(self, mock_post):
        """Test OAuth2 token refresh failure handling."""
        mock_post.side_effect = RequestException("Network error")

        publisher = BloggerPublisher(
            client_id="test_id",
            client_secret="test_secret",
            refresh_token="test_token",
            blog_id="123",
        )

        with pytest.raises(RuntimeError, match="OAuth2 token refresh failed"):
            publisher._refresh_access_token()

    def test_get_valid_access_token_new(self):
        """Test getting access token when none exists."""
        publisher = BloggerPublisher(
            client_id="test_id",
            client_secret="test_secret",
            refresh_token="test_token",
            blog_id="123",
        )

        with patch.object(publisher, "_refresh_access_token", return_value="test_token"):
            token = publisher._get_valid_access_token()
            assert token == "test_token"

    def test_get_valid_access_token_cached(self):
        """Test getting cached access token if still valid."""
        publisher = BloggerPublisher(
            client_id="test_id",
            client_secret="test_secret",
            refresh_token="test_token",
            blog_id="123",
        )
        publisher.access_token = "cached_token"
        publisher.token_expiry = datetime.now() + timedelta(minutes=5)

        token = publisher._get_valid_access_token()
        assert token == "cached_token"

    def test_get_valid_access_token_expired(self):
        """Test that expired token triggers refresh."""
        publisher = BloggerPublisher(
            client_id="test_id",
            client_secret="test_secret",
            refresh_token="test_token",
            blog_id="123",
        )
        publisher.access_token = "expired_token"
        publisher.token_expiry = datetime.now() - timedelta(minutes=1)

        with patch.object(publisher, "_refresh_access_token", return_value="new_token"):
            token = publisher._get_valid_access_token()
            assert token == "new_token"

    def test_embed_image_remote_url(self):
        """Test embedding a remote image URL."""
        publisher = BloggerPublisher(
            client_id="test_id",
            client_secret="test_secret",
            refresh_token="test_token",
            blog_id="123",
        )

        img_tag = publisher._embed_image("https://example.com/image.jpg")
        assert img_tag == '<img src="https://example.com/image.jpg" alt="Image" />'

    @patch("builtins.open", create=True)
    @patch("src.publisher.blogger.Path")
    def test_embed_image_local_file(self, mock_path, mock_open):
        """Test embedding a local image file."""
        mock_path_instance = MagicMock()
        mock_path_instance.exists.return_value = True
        mock_path.return_value = mock_path_instance

        mock_file = MagicMock()
        mock_file.read.return_value = b"fake_image_data"
        mock_open.return_value.__enter__.return_value = mock_file

        with patch("src.publisher.blogger.mimetypes.guess_type", return_value=("image/jpeg", None)):
            publisher = BloggerPublisher(
                client_id="test_id",
                client_secret="test_secret",
                refresh_token="test_token",
                blog_id="123",
            )

            img_tag = publisher._embed_image("/path/to/image.jpg")
            assert "data:image/jpeg;base64," in img_tag
            assert "<img" in img_tag

    def test_embed_image_file_not_found(self):
        """Test embedding non-existent local file."""
        with patch("src.publisher.blogger.Path") as mock_path:
            mock_path_instance = MagicMock()
            mock_path_instance.exists.return_value = False
            mock_path.return_value = mock_path_instance

            publisher = BloggerPublisher(
                client_id="test_id",
                client_secret="test_secret",
                refresh_token="test_token",
                blog_id="123",
            )

            img_tag = publisher._embed_image("/nonexistent/image.jpg")
            assert img_tag == ""

    @patch("src.publisher.blogger.requests.post")
    def test_make_api_request_success(self, mock_post):
        """Test successful API request."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"id": "123", "url": "https://blog.example.com/post/123"}
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response

        publisher = BloggerPublisher(
            client_id="test_id",
            client_secret="test_secret",
            refresh_token="test_token",
            blog_id="123",
        )
        publisher.access_token = "test_token"
        publisher.token_expiry = datetime.now() + timedelta(minutes=5)

        result = publisher._make_api_request("POST", "/blogs/123/posts/", {"title": "Test"})
        assert result["id"] == "123"

    @patch("src.publisher.blogger.requests.post")
    def test_make_api_request_retry_on_500(self, mock_post):
        """Test API request retry on server error."""
        mock_response_error = Mock()
        mock_response_error.status_code = 500
        mock_response_error.raise_for_status.side_effect = RequestException("Server error")

        mock_response_success = Mock()
        mock_response_success.status_code = 200
        mock_response_success.json.return_value = {"id": "123"}
        mock_response_success.raise_for_status = Mock()

        mock_post.side_effect = [mock_response_error, mock_response_success]

        publisher = BloggerPublisher(
            client_id="test_id",
            client_secret="test_secret",
            refresh_token="test_token",
            blog_id="123",
        )
        publisher.access_token = "test_token"
        publisher.token_expiry = datetime.now() + timedelta(minutes=5)

        result = publisher._make_api_request("POST", "/blogs/123/posts/", {"title": "Test"})
        assert result["id"] == "123"
        assert mock_post.call_count == 2

    @patch("src.publisher.blogger.requests.post")
    def test_publish_post_success(self, mock_post):
        """Test successful post publishing."""
        mock_response = Mock()
        mock_response.status_code = 201
        mock_response.json.return_value = {
            "id": "post123",
            "url": "https://blog.example.com/2024/01/test-post.html",
            "title": "Test Post",
            "published": "2024-01-15T10:30:00Z",
        }
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response

        publisher = BloggerPublisher(
            client_id="test_id",
            client_secret="test_secret",
            refresh_token="test_token",
            blog_id="123",
        )
        publisher.access_token = "test_token"
        publisher.token_expiry = datetime.now() + timedelta(minutes=5)

        result = publisher.publish_post(
            title="Test Post",
            content="<h1>Test Content</h1><p>This is test content.</p>",
            labels=["travel", "test"],
        )

        assert result.success is True
        assert result.url == "https://blog.example.com/2024/01/test-post.html"
        assert result.post_id == "post123"
        assert result.title == "Test Post"
        assert result.published_at is not None
        assert result.error_message is None

    @patch("src.publisher.blogger.requests.post")
    def test_publish_post_with_images(self, mock_post):
        """Test post publishing with embedded images."""
        mock_response = Mock()
        mock_response.status_code = 201
        mock_response.json.return_value = {
            "id": "post123",
            "url": "https://blog.example.com/post.html",
            "published": "2024-01-15T10:30:00Z",
        }
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response

        publisher = BloggerPublisher(
            client_id="test_id",
            client_secret="test_secret",
            refresh_token="test_token",
            blog_id="123",
        )
        publisher.access_token = "test_token"
        publisher.token_expiry = datetime.now() + timedelta(minutes=5)

        result = publisher.publish_post(
            title="Test Post with Images",
            content="<h1>Content</h1>\n<p>This is the content.</p>",
            labels=["travel"],
            images=["https://example.com/image.jpg"],
        )

        assert result.success is True
        # Verify that images were embedded in the content
        call_args = mock_post.call_args
        content_data = call_args[1]["json"]["content"]
        assert "https://example.com/image.jpg" in content_data

    def test_publish_post_empty_title(self):
        """Test that empty title returns error result."""
        publisher = BloggerPublisher(
            client_id="test_id",
            client_secret="test_secret",
            refresh_token="test_token",
            blog_id="123",
        )

        result = publisher.publish_post(
            title="",
            content="<p>Content</p>",
            labels=["test"],
        )

        assert result.success is False
        assert "Title cannot be empty" in result.error_message

    def test_publish_post_empty_content(self):
        """Test that empty content returns error result."""
        publisher = BloggerPublisher(
            client_id="test_id",
            client_secret="test_secret",
            refresh_token="test_token",
            blog_id="123",
        )

        result = publisher.publish_post(
            title="Test Title",
            content="",
            labels=["test"],
        )

        assert result.success is False
        assert "Content cannot be empty" in result.error_message

    @patch("src.publisher.blogger.requests.post")
    def test_publish_post_api_error(self, mock_post):
        """Test handling of API error during publish."""
        mock_post.side_effect = RequestException("API connection failed")

        publisher = BloggerPublisher(
            client_id="test_id",
            client_secret="test_secret",
            refresh_token="test_token",
            blog_id="123",
        )
        publisher.access_token = "test_token"
        publisher.token_expiry = datetime.now() + timedelta(minutes=5)

        result = publisher.publish_post(
            title="Test Post",
            content="<p>Content</p>",
            labels=["test"],
        )

        assert result.success is False
        assert result.error_message is not None
        assert "Failed to publish post" in result.error_message

    @patch("src.publisher.blogger.requests.post")
    def test_publish_post_with_labels(self, mock_post):
        """Test that labels are properly included in the post."""
        mock_response = Mock()
        mock_response.status_code = 201
        mock_response.json.return_value = {
            "id": "post123",
            "url": "https://blog.example.com/post.html",
        }
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response

        publisher = BloggerPublisher(
            client_id="test_id",
            client_secret="test_secret",
            refresh_token="test_token",
            blog_id="123",
        )
        publisher.access_token = "test_token"
        publisher.token_expiry = datetime.now() + timedelta(minutes=5)

        labels = ["travel", "hotels", "Paris", "luxury", "2024"]
        result = publisher.publish_post(
            title="Best Hotels in Paris",
            content="<p>Content</p>",
            labels=labels,
        )

        assert result.success is True
        call_args = mock_post.call_args
        sent_labels = call_args[1]["json"]["labels"]
        assert sent_labels == labels

    @patch("src.publisher.blogger.requests.post")
    def test_prepare_content_with_images(self, mock_post):
        """Test content preparation with images."""
        mock_response = Mock()
        mock_response.status_code = 201
        mock_response.json.return_value = {"id": "post123", "url": "https://blog.example.com/post.html"}
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response

        publisher = BloggerPublisher(
            client_id="test_id",
            client_secret="test_secret",
            refresh_token="test_token",
            blog_id="123",
        )
        publisher.access_token = "test_token"
        publisher.token_expiry = datetime.now() + timedelta(minutes=5)

        content = "<h1>Title</h1>\n<p>First paragraph</p>\n<p>Second paragraph</p>"
        result = publisher.publish_post(
            title="Test",
            content=content,
            labels=["test"],
            images=["https://example.com/img1.jpg", "https://example.com/img2.jpg"],
        )

        assert result.success is True
        call_args = mock_post.call_args
        sent_content = call_args[1]["json"]["content"]
        # Verify images are embedded
        assert "https://example.com/img1.jpg" in sent_content
        assert "https://example.com/img2.jpg" in sent_content


@pytest.fixture
def publisher():
    """Fixture providing a BloggerPublisher instance."""
    return BloggerPublisher(
        client_id="test_client_id",
        client_secret="test_client_secret",
        refresh_token="test_refresh_token",
        blog_id="123456789",
    )


@pytest.fixture
def mock_api_response():
    """Fixture providing a mock successful API response."""
    response = Mock()
    response.json.return_value = {
        "id": "post123",
        "url": "https://blogger.example.com/2024/01/test-post.html",
        "title": "Test Post",
        "published": "2024-01-15T10:30:00Z",
        "labels": ["travel", "test"],
    }
    response.raise_for_status = Mock()
    return response
