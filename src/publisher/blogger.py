"""
Blogger API v3 publisher for automated blog posting.

Handles OAuth2 authentication, post publishing, and error handling
for Google Blogger integration.
"""

import base64
import logging
import mimetypes
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

import requests
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google.auth.exceptions import RefreshError

logger = logging.getLogger(__name__)

# Blogger API endpoints
BLOGGER_API_BASE = "https://www.googleapis.com/blogger/v3"
OAUTH_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
BLOGGER_SCOPE = "https://www.googleapis.com/auth/blogger"

# Retry configuration
MAX_RETRIES = 3
RETRY_DELAY_BASE = 2  # seconds


@dataclass
class PublishResult:
    """Result of a blog post publishing operation.

    Attributes:
        url: The published post URL
        post_id: The Blogger post ID
        title: The post title
        published_at: Timestamp when the post was published
        success: Whether the publish operation succeeded
        error_message: Error message if the publish failed
    """

    url: Optional[str]
    post_id: Optional[str]
    title: str
    published_at: Optional[datetime]
    success: bool
    error_message: Optional[str]

    def to_dict(self) -> dict:
        """Convert result to dictionary."""
        return {
            "url": self.url,
            "post_id": self.post_id,
            "title": self.title,
            "published_at": self.published_at.isoformat() if self.published_at else None,
            "success": self.success,
            "error_message": self.error_message,
        }


class BloggerPublisher:
    """Publisher for Google Blogger using OAuth2 authentication.

    This class handles authentication via OAuth2 refresh tokens and publishes
    articles to Blogger using the Blogger v3 API.
    """

    def __init__(
        self,
        client_id: str,
        client_secret: str,
        refresh_token: str,
        blog_id: str,
    ):
        """Initialize the Blogger publisher.

        Args:
            client_id: OAuth2 client ID from Google Cloud Console
            client_secret: OAuth2 client secret from Google Cloud Console
            refresh_token: OAuth2 refresh token for offline access
            blog_id: Blogger blog ID to publish to

        Raises:
            ValueError: If required credentials are missing
        """
        if not all([client_id, client_secret, refresh_token, blog_id]):
            raise ValueError("client_id, client_secret, refresh_token, and blog_id are required")

        self.client_id = client_id
        self.client_secret = client_secret
        self.refresh_token = refresh_token
        self.blog_id = blog_id
        self.access_token: Optional[str] = None
        self.token_expiry: Optional[datetime] = None

        logger.info(f"BloggerPublisher initialized for blog ID: {blog_id}")

    def _refresh_access_token(self) -> str:
        """Refresh the OAuth2 access token using the refresh token.

        Returns:
            The new access token

        Raises:
            RuntimeError: If token refresh fails
        """
        logger.debug("Refreshing OAuth2 access token")

        data = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "refresh_token": self.refresh_token,
            "grant_type": "refresh_token",
        }

        try:
            response = requests.post(OAUTH_TOKEN_ENDPOINT, data=data, timeout=30)
            response.raise_for_status()

            token_data = response.json()
            self.access_token = token_data["access_token"]

            # Set token expiry (subtract 60 seconds buffer)
            expires_in = token_data.get("expires_in", 3600)
            self.token_expiry = datetime.now() + timedelta(seconds=expires_in - 60)

            logger.debug("Access token refreshed successfully")
            return self.access_token

        except requests.RequestException as e:
            logger.error(f"Failed to refresh access token: {e}")
            raise RuntimeError(f"OAuth2 token refresh failed: {e}") from e

    def _get_valid_access_token(self) -> str:
        """Get a valid access token, refreshing if necessary.

        Returns:
            A valid access token

        Raises:
            RuntimeError: If unable to obtain a valid token
        """
        # Check if current token is still valid
        if self.access_token and self.token_expiry:
            if datetime.now() < self.token_expiry:
                return self.access_token

        # Token expired or not yet obtained, refresh it
        return self._refresh_access_token()

    def _embed_image(self, image_path: str) -> str:
        """Embed an image in HTML content.

        Args:
            image_path: Path to local image file or remote URL

        Returns:
            HTML img tag or empty string if embedding fails
        """
        # Check if it's a remote URL
        if image_path.startswith(("http://", "https://")):
            return f'<img src="{image_path}" alt="Image" />'

        # Handle local file
        try:
            path = Path(image_path)
            if not path.exists():
                logger.warning(f"Image file not found: {image_path}")
                return ""

            # Get MIME type
            mime_type, _ = mimetypes.guess_type(image_path)
            if not mime_type or not mime_type.startswith("image/"):
                logger.warning(f"Unsupported image type: {image_path}")
                return ""

            # Read and encode image
            with open(path, "rb") as f:
                image_data = f.read()
                encoded = base64.b64encode(image_data).decode("ascii")

            # Create data URI
            data_uri = f"data:{mime_type};base64,{encoded}"
            return f'<img src="{data_uri}" alt="Image" />'

        except Exception as e:
            logger.error(f"Failed to embed image {image_path}: {e}")
            return ""

    def _prepare_content_with_images(
        self, content: str, images: Optional[list[str]] = None
    ) -> str:
        """Prepare content with embedded images.

        Args:
            content: HTML content
            images: List of image paths or URLs

        Returns:
            HTML content with images embedded
        """
        if not images:
            return content

        # Embed images at the beginning of content
        embedded_images = []
        for image_path in images:
            img_tag = self._embed_image(image_path)
            if img_tag:
                embedded_images.append(img_tag)

        if embedded_images:
            # Insert images after the first paragraph or heading
            lines = content.split("\n", 1)
            if len(lines) == 2:
                content = lines[0] + "\n" + "\n".join(embedded_images) + "\n" + lines[1]

        return content

    def _make_api_request(
        self,
        method: str,
        endpoint: str,
        data: Optional[dict] = None,
        retry_count: int = 0,
    ) -> dict:
        """Make an authenticated API request with retry logic.

        Args:
            method: HTTP method (GET, POST, etc.)
            endpoint: API endpoint path
            data: Request payload data
            retry_count: Current retry attempt number

        Returns:
            Response JSON data

        Raises:
            RuntimeError: If request fails after retries
        """
        url = f"{BLOGGER_API_BASE}{endpoint}"
        headers = {
            "Authorization": f"Bearer {self._get_valid_access_token()}",
            "Content-Type": "application/json",
        }

        try:
            logger.debug(f"Making {method} request to {endpoint}")

            if method.upper() == "GET":
                response = requests.get(url, headers=headers, params=data, timeout=30)
            elif method.upper() == "POST":
                response = requests.post(url, headers=headers, json=data, timeout=30)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")

            # Handle rate limiting
            if response.status_code == 429:
                if retry_count < MAX_RETRIES:
                    wait_time = RETRY_DELAY_BASE * (2 ** retry_count)
                    logger.warning(f"Rate limited, waiting {wait_time}s before retry")
                    time.sleep(wait_time)
                    return self._make_api_request(method, endpoint, data, retry_count + 1)

            # Handle other errors with retry
            if response.status_code >= 500 and retry_count < MAX_RETRIES:
                wait_time = RETRY_DELAY_BASE * (2 ** retry_count)
                logger.warning(
                    f"Server error {response.status_code}, retrying in {wait_time}s"
                )
                time.sleep(wait_time)
                return self._make_api_request(method, endpoint, data, retry_count + 1)

            response.raise_for_status()
            return response.json()

        except requests.RequestException as e:
            if retry_count < MAX_RETRIES:
                wait_time = RETRY_DELAY_BASE * (2 ** retry_count)
                logger.warning(f"Request failed: {e}, retrying in {wait_time}s")
                time.sleep(wait_time)
                return self._make_api_request(method, endpoint, data, retry_count + 1)

            logger.error(f"API request failed after {retry_count} retries: {e}")
            raise RuntimeError(f"Blogger API request failed: {e}") from e

    def publish_post(
        self,
        title: str,
        content: str,
        labels: list[str],
        images: Optional[list[str]] = None,
        dry_run: bool = False,
    ) -> PublishResult:
        """Publish a post to Blogger.

        Args:
            title: Post title
            content: Post HTML content
            labels: List of labels/tags for SEO
            images: Optional list of image paths or URLs to embed
            dry_run: If True, simulate publishing without actual API call

        Returns:
            PublishResult with publication details

        Example:
            >>> publisher = BloggerPublisher(
            ...     client_id="your-client-id",
            ...     client_secret="your-client-secret",
            ...     refresh_token="your-refresh-token",
            ...     blog_id="123456789"
            ... )
            >>> result = publisher.publish_post(
            ...     title="Best Hotels in Paris",
            ...     content="<h1>Best Hotels in Paris</h1>...",
            ...     labels=["travel", "hotels", "Paris"]
            ... )
            >>> if result.success:
            ...     print(f"Published: {result.url}")
        """
        if not title or not title.strip():
            return PublishResult(
                url=None,
                post_id=None,
                title=title,
                published_at=None,
                success=False,
                error_message="Title cannot be empty",
            )

        if not content or not content.strip():
            return PublishResult(
                url=None,
                post_id=None,
                title=title,
                published_at=None,
                success=False,
                error_message="Content cannot be empty",
            )

        logger.info(f"Publishing post: {title} (dry_run={dry_run})")

        # Handle dry run mode
        if dry_run:
            logger.info("DRY RUN: Skipping actual API call")
            return PublishResult(
                url=f"https://blog.example.com/dry-run/{int(time.time())}",
                post_id=f"dry-run-{int(time.time())}",
                title=title,
                published_at=datetime.now(),
                success=True,
                error_message=None,
            )

        try:
            # Prepare content with images
            prepared_content = self._prepare_content_with_images(content, images)

            # Prepare post data
            post_data = {
                "kind": "blogger#post",
                "blog": {"id": self.blog_id},
                "title": title,
                "content": prepared_content,
                "labels": labels,
            }

            # Make API request
            endpoint = f"/blogs/{self.blog_id}/posts/"
            response_data = self._make_api_request("POST", endpoint, post_data)

            # Extract response data
            post_id = response_data.get("id")
            post_url = response_data.get("url")

            # Parse published date
            published_at = None
            if published_str := response_data.get("published"):
                try:
                    published_at = datetime.fromisoformat(
                        published_str.replace("Z", "+00:00")
                    )
                except ValueError:
                    logger.warning(f"Failed to parse published date: {published_str}")

            logger.info(f"Successfully published post: {post_url}")

            return PublishResult(
                url=post_url,
                post_id=post_id,
                title=title,
                published_at=published_at,
                success=True,
                error_message=None,
            )

        except Exception as e:
            error_message = f"Failed to publish post: {str(e)}"
            logger.error(error_message)
            return PublishResult(
                url=None,
                post_id=None,
                title=title,
                published_at=None,
                success=False,
                error_message=error_message,
            )


# Import timedelta for token expiry calculation
from datetime import timedelta
