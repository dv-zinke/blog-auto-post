"""Content generation using Google Gemini API for travel blog articles."""

import time
import logging
from dataclasses import dataclass
from typing import Optional
from datetime import datetime, timedelta
import google.generativeai as genai
from google.generativeai.types import GenerateContentResponse

from src.config import Config

logger = logging.getLogger(__name__)

# Constants for content generation
MIN_WORD_COUNT = 1000
MAX_WORD_COUNT = 2000
DEFAULT_WORD_COUNT = 1500
RATE_LIMIT_PER_MINUTE = 15


@dataclass
class Article:
    """Generated article data structure."""

    title: str
    content: str  # HTML formatted content
    keyword: str
    language: str
    word_count: int
    generated_at: datetime

    def to_dict(self) -> dict:
        """Convert article to dictionary."""
        return {
            "title": self.title,
            "content": self.content,
            "keyword": self.keyword,
            "language": self.language,
            "word_count": self.word_count,
            "generated_at": self.generated_at.isoformat(),
        }


class RateLimiter:
    """Rate limiter for Gemini API calls."""

    def __init__(self, calls_per_minute: int = RATE_LIMIT_PER_MINUTE):
        """Initialize rate limiter.

        Args:
            calls_per_minute: Maximum API calls allowed per minute
        """
        self.calls_per_minute = calls_per_minute
        self.call_timestamps: list[datetime] = []

    def wait_if_needed(self) -> None:
        """Wait if rate limit would be exceeded."""
        now = datetime.now()

        # Remove timestamps older than 1 minute
        minute_ago = now - timedelta(minutes=1)
        self.call_timestamps = [ts for ts in self.call_timestamps if ts > minute_ago]

        # Check if we've hit the limit
        if len(self.call_timestamps) >= self.calls_per_minute:
            # Calculate wait time
            oldest_call = self.call_timestamps[0]
            wait_until = oldest_call + timedelta(minutes=1)
            wait_seconds = (wait_until - now).total_seconds()

            if wait_seconds > 0:
                logger.info(f"Rate limit reached, waiting {wait_seconds:.1f} seconds")
                time.sleep(wait_seconds)
                # Clean up old timestamps after waiting
                now = datetime.now()
                minute_ago = now - timedelta(minutes=1)
                self.call_timestamps = [ts for ts in self.call_timestamps if ts > minute_ago]

        # Record this call
        self.call_timestamps.append(now)


class ContentGenerator:
    """Generate travel/hotel blog articles using Google Gemini AI."""

    def __init__(self, api_key: str, config_obj: Optional[Config] = None):
        """Initialize the content generator.

        Args:
            api_key: Gemini API key
            config_obj: Optional Config object for additional settings
        """
        self.api_key = api_key
        self.config = config_obj

        if not self.api_key:
            raise ValueError("Gemini API key is required")

        genai.configure(api_key=self.api_key)
        self.model = genai.GenerativeModel("gemini-2.0-flash-exp")
        self.rate_limiter = RateLimiter()

        logger.info("ContentGenerator initialized with Gemini API")

    def _build_prompt(self, keyword: str, language: str, word_count: int) -> str:
        """Build the prompt for article generation.

        Args:
            keyword: Target SEO keyword
            language: Target language code
            word_count: Target word count

        Returns:
            Formatted prompt string
        """
        language_map = {
            "en": "English",
            "ko": "Korean",
            "ja": "Japanese",
            "es": "Spanish",
            "zh": "Chinese",
        }

        target_language = language_map.get(language, language)

        prompt = f"""You are an expert travel writer specializing in hotel recommendations and travel tips.

Write a comprehensive, engaging travel article about "{keyword}" in {target_language}.

Requirements:
- Target word count: {word_count} words (minimum {MIN_WORD_COUNT}, maximum {MAX_WORD_COUNT})
- Include the keyword "{keyword}" naturally in the title and at least 3 subheadings
- Write in a friendly, informative tone that's helpful for travelers
- Include practical travel tips and insider advice
- Mention specific hotels or accommodations naturally (we'll add affiliate links later)
- Format content in proper HTML with the following structure:
  * One h1 heading (title)
  * Multiple h2 subheadings
  * Use p tags for paragraphs
  * Use ul/li for bullet points when listing tips or recommendations
  * Avoid generic fluff - be specific and practical

Article structure (HTML format):
<h1>[Engaging title with keyword]</h1>

<h2>Introduction</h2>
<p>[Compelling introduction about {keyword}]</p>

<h2>[Subheading with keyword]</h2>
<p>[Detailed content with practical tips]</p>
<h3>[Sub-subheading if needed]</h3>
<p>[More specific details]</p>
<ul>
<li>[Practical tip 1]</li>
<li>[Practical tip 2]</li>
<li>[Practical tip 3]</li>
</ul>

<h2>[Another subheading]</h2>
<p>[More valuable content]</p>

<h2>Where to Stay</h2>
<p>[Mention 2-3 specific hotels or accommodations with brief descriptions]</p>

<h2>Final Thoughts</h2>
<p>[Concluding paragraph]</p>

Remember: Be specific, practical, and engaging. Write like a knowledgeable travel friend sharing insider tips."""

        return prompt

    def _extract_word_count(self, text: str) -> int:
        """Extract word count from text.

        Args:
            text: Text to count words in

        Returns:
            Number of words
        """
        # Remove HTML tags for word counting
        import re
        clean_text = re.sub(r'<[^>]+>', '', text)
        words = clean_text.split()
        return len(words)

    def _validate_html_structure(self, html_content: str) -> bool:
        """Validate that HTML content has proper structure.

        Args:
            html_content: HTML content to validate

        Returns:
            True if valid structure, False otherwise
        """
        import re

        # Check for required HTML elements
        has_h1 = bool(re.search(r'<h1[^>]*>', html_content))
        has_h2 = bool(re.search(r'<h2[^>]*>', html_content))
        has_p = bool(re.search(r'<p[^>]*>', html_content))

        if not all([has_h1, has_h2, has_p]):
            logger.warning("HTML content missing required structure elements")
            return False

        return True

    def generate_article(
        self,
        keyword: str,
        language: str = "en",
        word_count: int = DEFAULT_WORD_COUNT
    ) -> Article:
        """Generate a travel article for the given keyword.

        Args:
            keyword: Target SEO keyword for the article
            language: Target language code (default: "en")
            word_count: Target word count (default: 1500)

        Returns:
            Article object with title and HTML content

        Raises:
            ValueError: If parameters are invalid
            RuntimeError: If API call fails after retries
        """
        # Validate inputs
        if not keyword or not keyword.strip():
            raise ValueError("Keyword cannot be empty")

        if word_count < MIN_WORD_COUNT or word_count > MAX_WORD_COUNT:
            raise ValueError(
                f"Word count must be between {MIN_WORD_COUNT} and {MAX_WORD_COUNT}"
            )

        logger.info(f"Generating article for keyword: {keyword} (language: {language}, words: {word_count})")

        # Build prompt
        prompt = self._build_prompt(keyword, language, word_count)

        # Rate limiting
        self.rate_limiter.wait_if_needed()

        # Generate content with retry logic
        max_retries = 3
        last_error = None

        for attempt in range(max_retries):
            try:
                logger.debug(f"API call attempt {attempt + 1}/{max_retries}")
                response: GenerateContentResponse = self.model.generate_content(prompt)

                # Extract generated text
                content = response.text

                if not content:
                    raise RuntimeError("Empty response from Gemini API")

                # Extract title (first h1)
                import re
                h1_match = re.search(r'<h1[^>]*>(.*?)</h1>', content, re.DOTALL)
                if h1_match:
                    title = h1_match.group(1).strip()
                    # Clean HTML from title
                    title = re.sub(r'<[^>]+>', '', title)
                else:
                    # Fallback: use first line or generate title
                    lines = content.split('\n')
                    title = lines[0].strip() if lines else f"{keyword}: A Complete Travel Guide"
                    # Remove any HTML from fallback title
                    title = re.sub(r'<[^>]+>', '', title)
                    if not title:
                        title = f"{keyword}: A Complete Travel Guide"

                # Validate HTML structure
                if not self._validate_html_structure(content):
                    logger.warning("Generated content may not have proper HTML structure")

                # Count actual words
                actual_word_count = self._extract_word_count(content)
                logger.info(f"Generated article with {actual_word_count} words")

                # Check if word count is within acceptable range
                if actual_word_count < MIN_WORD_COUNT:
                    logger.warning(
                        f"Article word count ({actual_word_count}) below minimum ({MIN_WORD_COUNT})"
                    )
                elif actual_word_count > MAX_WORD_COUNT:
                    logger.warning(
                        f"Article word count ({actual_word_count}) above maximum ({MAX_WORD_COUNT})"
                    )

                article = Article(
                    title=title,
                    content=content,
                    keyword=keyword,
                    language=language,
                    word_count=actual_word_count,
                    generated_at=datetime.now(),
                )

                logger.info(f"Successfully generated article: {title}")
                return article

            except Exception as e:
                last_error = e
                logger.warning(f"Attempt {attempt + 1} failed: {str(e)}")

                if attempt < max_retries - 1:
                    # Exponential backoff
                    wait_time = 2 ** attempt * 5
                    logger.info(f"Retrying in {wait_time} seconds...")
                    time.sleep(wait_time)
                    # Update rate limiter before retry
                    self.rate_limiter.wait_if_needed()

        # All retries failed
        raise RuntimeError(f"Failed to generate article after {max_retries} attempts: {last_error}")
