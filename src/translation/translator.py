"""Translation module using Google Gemini API with HTML preservation."""

import time
import logging
from dataclasses import dataclass
from typing import Optional
from datetime import datetime, timedelta
from bs4 import BeautifulSoup, Tag, NavigableString
import google.generativeai as genai
from google.generativeai.types import GenerateContentResponse

from src.config import Config

logger = logging.getLogger(__name__)

# Constants for translation
RATE_LIMIT_PER_MINUTE = 15
SUPPORTED_LANGUAGES = {
    "en": "English",
    "ko": "Korean",
    "ja": "Japanese",
    "es": "Spanish",
}


class RateLimiter:
    """Rate limiter for Gemini API calls.

    Reused from content/generator.py pattern for consistency.
    """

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


@dataclass
class TranslationResult:
    """Result of a translation operation."""

    original_text: str
    translated_text: str
    source_lang: str
    target_lang: str
    translated_at: datetime

    def to_dict(self) -> dict:
        """Convert translation result to dictionary."""
        return {
            "original_text": self.original_text,
            "translated_text": self.translated_text,
            "source_lang": self.source_lang,
            "target_lang": self.target_lang,
            "translated_at": self.translated_at.isoformat(),
        }


class Translator:
    """Translate content using Google Gemini AI with HTML structure preservation."""

    def __init__(self, api_key: str):
        """Initialize the translator.

        Args:
            api_key: Gemini API key

        Raises:
            ValueError: If API key is not provided
        """
        self.api_key = api_key

        if not self.api_key:
            raise ValueError("Gemini API key is required")

        genai.configure(api_key=self.api_key)
        self.model = genai.GenerativeModel("gemini-2.0-flash-exp")
        self.rate_limiter = RateLimiter()

        logger.info("Translator initialized with Gemini API")

    def _build_translation_prompt(
        self, text: str, target_lang: str, source_lang: str = "en"
    ) -> str:
        """Build the prompt for translation.

        Args:
            text: Text to translate
            target_lang: Target language code
            source_lang: Source language code

        Returns:
            Formatted prompt string
        """
        target_language = SUPPORTED_LANGUAGES.get(target_lang, target_lang)
        source_language = SUPPORTED_LANGUAGES.get(source_lang, source_lang)

        prompt = f"""You are a professional translator. Translate the following text from {source_language} to {target_language}.

Important instructions:
1. Provide ONLY the translation, no explanations or additional text
2. Maintain the original tone and style
3. Preserve any technical terms or proper nouns
4. For travel/hotel content, use natural, engaging language
5. Keep the translation accurate but natural, not word-for-word literal

Text to translate:
{text}

Translation:"""

        return prompt

    def _translate_text(self, text: str, target_lang: str, source_lang: str = "en") -> str:
        """Translate plain text using Gemini API.

        Args:
            text: Text to translate
            target_lang: Target language code
            source_lang: Source language code

        Returns:
            Translated text

        Raises:
            RuntimeError: If translation fails after retries
        """
        if not text or not text.strip():
            return text

        logger.debug(f"Translating text from {source_lang} to {target_lang}")

        # Build prompt
        prompt = self._build_translation_prompt(text, target_lang, source_lang)

        # Rate limiting
        self.rate_limiter.wait_if_needed()

        # Generate translation with retry logic
        max_retries = 3
        last_error = None

        for attempt in range(max_retries):
            try:
                logger.debug(f"API call attempt {attempt + 1}/{max_retries}")
                response: GenerateContentResponse = self.model.generate_content(prompt)

                # Extract translated text
                translated = response.text.strip() if response.text else ""

                if not translated:
                    raise RuntimeError("Empty response from Gemini API")

                logger.debug(f"Translation successful: {len(translated)} chars")
                return translated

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
        raise RuntimeError(f"Failed to translate after {max_retries} attempts: {last_error}")

    def translate(self, content: str, target_lang: str, source_lang: str = "en") -> str:
        """Translate content while preserving HTML structure.

        Parses HTML content, translates only text nodes, and preserves
        all HTML tags and attributes (href, class, etc.).

        Args:
            content: HTML content to translate
            target_lang: Target language code (en, ko, ja, es)
            source_lang: Source language code (default: "en")

        Returns:
            Translated HTML content with preserved structure

        Raises:
            ValueError: If target language is not supported
            RuntimeError: If translation fails
        """
        if target_lang not in SUPPORTED_LANGUAGES:
            raise ValueError(
                f"Unsupported target language: {target_lang}. "
                f"Supported languages: {list(SUPPORTED_LANGUAGES.keys())}"
            )

        if not content or not content.strip():
            return content

        # Check if content contains HTML
        if "<" not in content or ">" not in content:
            # Plain text, translate directly
            logger.debug("Content appears to be plain text, translating directly")
            return self._translate_text(content, target_lang, source_lang)

        # Parse HTML
        try:
            soup = BeautifulSoup(content, "html.parser")
        except Exception as e:
            logger.warning(f"Failed to parse HTML, treating as plain text: {e}")
            return self._translate_text(content, target_lang, source_lang)

        # Translate text nodes while preserving HTML structure
        for element in soup.descendants:
            if isinstance(element, NavigableString) and element.strip():
                # Skip script and style content
                if element.parent and element.parent.name in ["script", "style"]:
                    continue

                try:
                    # Translate the text
                    translated = self._translate_text(
                        element.strip(), target_lang, source_lang
                    )
                    # Replace with translated text
                    element.replace_with(translated)
                except Exception as e:
                    logger.warning(f"Failed to translate text node: {e}")
                    # Keep original text if translation fails
                    continue

        translated_html = str(soup)
        logger.info(f"Translated HTML content: {len(translated_html)} chars")
        return translated_html

    def translate_batch(
        self, contents: list[str], target_lang: str, source_lang: str = "en"
    ) -> list[str]:
        """Translate multiple contents efficiently.

        Processes multiple translations with rate limiting to respect
        Gemini free tier limits.

        Args:
            contents: List of HTML content strings to translate
            target_lang: Target language code
            source_lang: Source language code (default: "en")

        Returns:
            List of translated HTML contents in the same order

        Raises:
            ValueError: If contents list is empty or target language not supported
        """
        if not contents:
            raise ValueError("Contents list cannot be empty")

        if target_lang not in SUPPORTED_LANGUAGES:
            raise ValueError(
                f"Unsupported target language: {target_lang}. "
                f"Supported languages: {list(SUPPORTED_LANGUAGES.keys())}"
            )

        logger.info(f"Translating batch of {len(contents)} contents to {target_lang}")
        results = []

        for i, content in enumerate(contents):
            try:
                logger.debug(f"Translating content {i + 1}/{len(contents)}")
                translated = self.translate(content, target_lang, source_lang)
                results.append(translated)
            except Exception as e:
                logger.error(f"Failed to translate content {i + 1}: {e}")
                # Append original content on failure
                results.append(content)

        logger.info(f"Batch translation complete: {len(results)} results")
        return results

    def detect_language(self, text: str) -> str:
        """Detect the language of the given text.

        Uses Gemini API to detect the source language.

        Args:
            text: Text to detect language for

        Returns:
            Detected language code (en, ko, ja, es, or unknown)

        Note:
            This is an optional feature. For production use, consider
            using a dedicated language detection library like langdetect.
        """
        if not text or not text.strip():
            return "unknown"

        logger.debug("Detecting language for text")

        # Build language detection prompt
        prompt = f"""Detect the language of the following text. Respond with ONLY the language code: en (English), ko (Korean), ja (Japanese), es (Spanish), or unknown if uncertain.

Text:
{text[:500]}  # Limit to first 500 chars for efficiency

Language code:"""

        try:
            # Rate limiting
            self.rate_limiter.wait_if_needed()

            response = self.model.generate_content(prompt)
            detected = response.text.strip().lower()

            # Validate detected language
            if detected in SUPPORTED_LANGUAGES:
                logger.info(f"Detected language: {detected}")
                return detected
            else:
                logger.warning(f"Unknown language detected: {detected}, defaulting to en")
                return "en"

        except Exception as e:
            logger.warning(f"Language detection failed: {e}, defaulting to en")
            return "en"

    def translate_with_result(
        self, content: str, target_lang: str, source_lang: str = "en"
    ) -> TranslationResult:
        """Translate content and return detailed result.

        Args:
            content: HTML content to translate
            target_lang: Target language code
            source_lang: Source language code (default: "en")

        Returns:
            TranslationResult object with translation details
        """
        translated = self.translate(content, target_lang, source_lang)

        return TranslationResult(
            original_text=content,
            translated_text=translated,
            source_lang=source_lang,
            target_lang=target_lang,
            translated_at=datetime.now(),
        )
