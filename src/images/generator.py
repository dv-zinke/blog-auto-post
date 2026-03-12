"""Image generation and sourcing using Unsplash API."""

import os
import logging
import time
import hashlib
from dataclasses import dataclass
from datetime import datetime
from typing import Optional
from urllib import error as urllib_error
from urllib.request import Request, urlopen
import json

logger = logging.getLogger(__name__)

# Constants
UNSPLASH_API_URL = "https://api.unsplash.com/search/photos"
RATE_LIMIT_PER_HOUR = 50  # Free tier limit
DEFAULT_IMAGE_DIR = "static/images"
REQUEST_TIMEOUT = 10  # seconds


@dataclass
class ImageResult:
    """Result of image generation operation."""

    url: str  # Remote URL of the image
    local_path: str  # Local file path
    source: str  # Source of the image (unsplash, placeholder, fallback)
    keyword: str  # Search keyword used
    width: int  # Image width
    height: int  # Image height

    def to_dict(self) -> dict:
        """Convert image result to dictionary."""
        return {
            "url": self.url,
            "local_path": self.local_path,
            "source": self.source,
            "keyword": self.keyword,
            "width": self.width,
            "height": self.height,
        }


class ImageGenerator:
    """Generate and source images for travel blog articles.

    Uses Unsplash API as the primary source with fallback to placeholder images
    when the API is unavailable or rate limited.
    """

    # Travel-themed placeholder images (using Unsplash Source with direct access)
    PLACEHOLDER_IMAGES = {
        "hotel": "https://images.unsplash.com/photo-1566073771259-6a8506099945?w=1200&h=800&fit=crop",
        "beach": "https://images.unsplash.com/photo-1507525428034-b723cf961d3e?w=1200&h=800&fit=crop",
        "mountain": "https://images.unsplash.com/photo-1464822759023-fed622ff2c3b?w=1200&h=800&fit=crop",
        "city": "https://images.unsplash.com/photo-1477959858617-67f85cf4f1df?w=1200&h=800&fit=crop",
        "resort": "https://images.unsplash.com/photo-1582719508461-905c673771fd?w=1200&h=800&fit=crop",
        "travel": "https://images.unsplash.com/photo-1488646953014-85cb44e25828?w=1200&h=800&fit=crop",
        "vacation": "https://images.unsplash.com/photo-1501785888041-af3ef285b470?w=1200&h=800&fit=crop",
        "default": "https://images.unsplash.com/photo-1542314831-068cd1dbfeeb?w=1200&h=800&fit=crop",
    }

    def __init__(
        self,
        unsplash_access_key: Optional[str] = None,
        gemini_api_key: Optional[str] = None,
        image_dir: str = DEFAULT_IMAGE_DIR
    ):
        """Initialize the image generator.

        Args:
            unsplash_access_key: Unsplash API access key (optional)
            gemini_api_key: Gemini API key for future AI image generation (optional)
            image_dir: Directory to store downloaded images
        """
        self.unsplash_access_key = unsplash_access_key
        self.gemini_api_key = gemini_api_key
        self.image_dir = image_dir

        # Ensure image directory exists
        os.makedirs(self.image_dir, exist_ok=True)

        # Rate limiting state
        self.request_count = 0
        self.last_reset_time = datetime.now()

        logger.info(f"ImageGenerator initialized with image_dir: {self.image_dir}")

    def _check_rate_limit(self) -> bool:
        """Check if we're within rate limits.

        Returns:
            True if we can make a request, False if rate limited
        """
        now = datetime.now()

        # Reset counter if an hour has passed
        if (now - self.last_reset_time).total_seconds() > 3600:
            self.request_count = 0
            self.last_reset_time = now

        # Check if we've hit the limit
        if self.request_count >= RATE_LIMIT_PER_HOUR:
            logger.warning(f"Rate limit reached: {self.request_count}/{RATE_LIMIT_PER_HOUR} requests")
            return False

        return True

    def _sanitize_filename(self, keyword: str) -> str:
        """Sanitize keyword for use as filename.

        Args:
            keyword: Search keyword

        Returns:
            Sanitized filename-safe string
        """
        # Remove special characters, replace spaces with underscores
        sanitized = keyword.lower()
        sanitized = "".join(c if c.isalnum() or c in (" ", "-", "_") else "_" for c in sanitized)
        sanitized = sanitized.replace(" ", "_")
        # Limit length
        return sanitized[:50]

    def _generate_filename(self, keyword: str) -> str:
        """Generate unique filename for image.

        Args:
            keyword: Search keyword

        Returns:
            Unique filename with timestamp
        """
        sanitized = self._sanitize_filename(keyword)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        # Create hash for uniqueness
        hash_part = hashlib.md5(f"{sanitized}{timestamp}".encode()).hexdigest()[:8]
        return f"{sanitized}_{timestamp}_{hash_part}.jpg"

    def _download_image(self, url: str, local_path: str) -> bool:
        """Download image from URL to local path.

        Args:
            url: Remote image URL
            local_path: Local file path to save image

        Returns:
            True if download successful, False otherwise
        """
        try:
            logger.debug(f"Downloading image from {url}")

            # Create request with user agent to avoid blocking
            req = Request(url, headers={"User-Agent": "Mozilla/5.0 (Travel Blog Bot)"})

            with urlopen(req, timeout=REQUEST_TIMEOUT) as response:
                if response.status == 200:
                    image_data = response.read()

                    # Write to file
                    with open(local_path, "wb") as f:
                        f.write(image_data)

                    logger.debug(f"Image saved to {local_path}")
                    return True
                else:
                    logger.warning(f"Failed to download image: HTTP {response.status}")
                    return False

        except urllib_error.URLError as e:
            logger.warning(f"URL error downloading image: {e}")
            return False
        except Exception as e:
            logger.warning(f"Error downloading image: {e}")
            return False

    def search_images(self, keyword: str, count: int = 1) -> list[str]:
        """Search for images using Unsplash API.

        Args:
            keyword: Search keyword
            count: Number of images to return

        Returns:
            List of image URLs
        """
        if not self.unsplash_access_key:
            logger.warning("No Unsplash access key provided")
            return []

        if not self._check_rate_limit():
            logger.warning("Rate limit exceeded, using fallback")
            return []

        try:
            # Build API request
            params = {
                "query": keyword,
                "per_page": min(count, 10),  # API limit
                "orientation": "landscape",
            }
            query_string = "&".join(f"{k}={v}" for k, v in params.items())
            url = f"{UNSPLASH_API_URL}?{query_string}&client_id={self.unsplash_access_key}"

            logger.debug(f"Searching Unsplash for: {keyword}")

            req = Request(url, headers={"User-Agent": "Mozilla/5.0 (Travel Blog Bot)"})

            with urlopen(req, timeout=REQUEST_TIMEOUT) as response:
                if response.status == 200:
                    data = json.loads(response.read().decode())

                    # Extract image URLs
                    urls = []
                    for photo in data.get("results", []):
                        img_url = photo.get("urls", {}).get("regular")
                        if img_url:
                            urls.append(img_url)

                    self.request_count += 1
                    logger.info(f"Found {len(urls)} images for '{keyword}'")
                    return urls
                elif response.status == 401:
                    logger.error("Invalid Unsplash access key")
                    return []
                elif response.status == 403:
                    logger.warning("Unsplash rate limit exceeded")
                    self.request_count = RATE_LIMIT_PER_HOUR  # Mark as exceeded
                    return []
                else:
                    logger.warning(f"Unsplash API returned status {response.status}")
                    return []

        except urllib_error.URLError as e:
            logger.warning(f"Network error searching Unsplash: {e}")
            return []
        except Exception as e:
            logger.warning(f"Error searching Unsplash: {e}")
            return []

    def _get_placeholder_image(self, keyword: str) -> str:
        """Get a placeholder image URL based on keyword.

        Args:
            keyword: Search keyword

        Returns:
            Placeholder image URL
        """
        keyword_lower = keyword.lower()

        # Find matching category
        for category, url in self.PLACEHOLDER_IMAGES.items():
            if category in keyword_lower:
                logger.debug(f"Using placeholder image for category: {category}")
                return url

        # Default fallback
        logger.debug("Using default placeholder image")
        return self.PLACEHOLDER_IMAGES["default"]

    def generate_image(self, keyword: str) -> ImageResult:
        """Generate or source an image for the given keyword.

        Args:
            keyword: Search keyword for the image

        Returns:
            ImageResult with URL, local path, and metadata

        Raises:
            ValueError: If keyword is empty
        """
        if not keyword or not keyword.strip():
            raise ValueError("Keyword cannot be empty")

        logger.info(f"Generating image for keyword: {keyword}")

        # Try Unsplash API first
        image_url = None
        source = "fallback"

        if self.unsplash_access_key:
            urls = self.search_images(keyword, count=1)
            if urls:
                image_url = urls[0]
                source = "unsplash"

        # Fallback to placeholder if API failed or not available
        if not image_url:
            image_url = self._get_placeholder_image(keyword)
            logger.info(f"Using placeholder image for '{keyword}'")

        # Generate local filename
        filename = self._generate_filename(keyword)
        local_path = os.path.join(self.image_dir, filename)

        # Download image locally
        success = self._download_image(image_url, local_path)

        if not success:
            # If download fails, still return result with remote URL
            logger.warning(f"Failed to download image, using remote URL only")
            local_path = ""

        # Standard dimensions (assumed since we may not have actual dimensions)
        width, height = 1200, 800

        result = ImageResult(
            url=image_url,
            local_path=local_path,
            source=source,
            keyword=keyword,
            width=width,
            height=height,
        )

        logger.info(f"Image generated: {source} - {image_url}")
        return result

    def generate_batch(self, keywords: list[str]) -> list[ImageResult]:
        """Generate images for multiple keywords.

        Args:
            keywords: List of search keywords

        Returns:
            List of ImageResult objects
        """
        results = []

        for keyword in keywords:
            try:
                result = self.generate_image(keyword)
                results.append(result)

                # Small delay to be respectful
                time.sleep(0.5)

            except Exception as e:
                logger.error(f"Error generating image for '{keyword}': {e}")
                continue

        logger.info(f"Generated {len(results)} images from {len(keywords)} keywords")
        return results
