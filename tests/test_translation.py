"""
Test suite for the translation module.

Tests the Translator class functionality including:
- Translation with mocked Gemini API
- HTML structure preservation
- Batch translation
- Language detection
- Rate limiting
- All supported languages
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
from bs4 import BeautifulSoup

from src.translation.translator import Translator, RateLimiter, TranslationResult, SUPPORTED_LANGUAGES


class TestRateLimiter:
    """Test the RateLimiter class."""

    def test_rate_limiter_initialization(self):
        """Test RateLimiter initialization."""
        limiter = RateLimiter(calls_per_minute=10)
        assert limiter.calls_per_minute == 10
        assert len(limiter.call_timestamps) == 0

    def test_rate_limiter_default_initialization(self):
        """Test RateLimiter with default parameters."""
        limiter = RateLimiter()
        assert limiter.calls_per_minute == 15  # Default value

    def test_rate_limiter_no_wait_needed(self):
        """Test rate limiter when under limit."""
        limiter = RateLimiter(calls_per_minute=60)
        # Should not wait as we haven't made any calls
        limiter.wait_if_needed()
        assert len(limiter.call_timestamps) == 1

    def test_rate_limiter_records_calls(self):
        """Test that rate limiter records calls."""
        limiter = RateLimiter(calls_per_minute=60)
        limiter.wait_if_needed()
        limiter.wait_if_needed()
        assert len(limiter.call_timestamps) == 2

    @patch('time.sleep')
    def test_rate_limiter_waits_when_limit_reached(self, mock_sleep):
        """Test rate limiter waits when limit is reached."""
        limiter = RateLimiter(calls_per_minute=1)
        # First call should be allowed
        limiter.wait_if_needed()
        assert len(limiter.call_timestamps) == 1

        # Second call should trigger wait (but we mock sleep, so timestamps aren't cleaned)
        limiter.wait_if_needed()
        assert mock_sleep.called
        # When sleep is mocked, both timestamps remain (no actual time passes)
        assert len(limiter.call_timestamps) == 2


class TestTranslationResult:
    """Test the TranslationResult dataclass."""

    def test_translation_result_creation(self):
        """Test creating a TranslationResult instance."""
        result = TranslationResult(
            original_text="Hello world",
            translated_text="Hola mundo",
            source_lang="en",
            target_lang="es",
            translated_at=datetime.now()
        )
        assert result.original_text == "Hello world"
        assert result.translated_text == "Hola mundo"
        assert result.source_lang == "en"
        assert result.target_lang == "es"

    def test_translation_result_to_dict(self):
        """Test converting TranslationResult to dictionary."""
        now = datetime.now()
        result = TranslationResult(
            original_text="Hello",
            translated_text="Hola",
            source_lang="en",
            target_lang="es",
            translated_at=now
        )
        result_dict = result.to_dict()
        assert result_dict["original_text"] == "Hello"
        assert result_dict["translated_text"] == "Hola"
        assert result_dict["source_lang"] == "en"
        assert result_dict["target_lang"] == "es"
        assert "translated_at" in result_dict


class TestTranslator:
    """Test the Translator class."""

    def test_translator_initialization(self):
        """Test Translator initialization."""
        translator = Translator(api_key="test-api-key")
        assert translator.api_key == "test-api-key"
        assert translator.model is not None
        assert translator.rate_limiter is not None

    def test_translator_initialization_no_api_key(self):
        """Test Translator initialization fails without API key."""
        with pytest.raises(ValueError, match="Gemini API key is required"):
            Translator(api_key="")

    def test_translator_supported_languages(self):
        """Test that all supported languages are available."""
        assert "en" in SUPPORTED_LANGUAGES
        assert "ko" in SUPPORTED_LANGUAGES
        assert "ja" in SUPPORTED_LANGUAGES
        assert "es" in SUPPORTED_LANGUAGES
        assert len(SUPPORTED_LANGUAGES) == 4

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_translator_builds_prompt(self, mock_model, mock_configure):
        """Test translation prompt building."""
        translator = Translator(api_key="test-key")
        prompt = translator._build_translation_prompt("Hello", "es", "en")

        assert "translate" in prompt.lower()
        assert "English" in prompt
        assert "Spanish" in prompt
        assert "Hello" in prompt

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_translator_builds_prompt_with_custom_lang(self, mock_model, mock_configure):
        """Test translation prompt building with custom languages."""
        translator = Translator(api_key="test-key")
        prompt = translator._build_translation_prompt("Hello", "ko", "en")

        assert "Korean" in prompt
        assert "English" in prompt

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_translate_plain_text(self, mock_model, mock_configure):
        """Test translating plain text."""
        # Setup mock
        mock_response = Mock()
        mock_response.text = "Hola mundo"
        mock_instance = Mock()
        mock_instance.generate_content.return_value = mock_response
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")
        result = translator._translate_text("Hello world", "es", "en")

        assert result == "Hola mundo"
        assert mock_instance.generate_content.called

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_translate_empty_text(self, mock_model, mock_configure):
        """Test translating empty text returns empty."""
        mock_instance = Mock()
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")
        result = translator._translate_text("", "es", "en")

        assert result == ""
        # Should not call API for empty text
        assert not mock_instance.generate_content.called

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_translate_whitespace_text(self, mock_model, mock_configure):
        """Test translating whitespace-only text."""
        mock_instance = Mock()
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")
        result = translator._translate_text("   ", "es", "en")

        assert result == "   "
        assert not mock_instance.generate_content.called

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_translate_with_retry(self, mock_model, mock_configure):
        """Test translation retry logic on API failure."""
        # Setup mock to fail twice, then succeed
        mock_response = Mock()
        mock_response.text = "Translated text"
        mock_instance = Mock()
        mock_instance.generate_content.side_effect = [
            Exception("API Error"),
            Exception("API Error"),
            mock_response
        ]
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")
        with patch('time.sleep'):  # Mock sleep to speed up test
            result = translator._translate_text("Text", "es", "en")

        assert result == "Translated text"
        assert mock_instance.generate_content.call_count == 3

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_translate_unsupported_language(self, mock_model, mock_configure):
        """Test translation with unsupported target language."""
        mock_instance = Mock()
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")
        with pytest.raises(ValueError, match="Unsupported target language"):
            translator.translate("Hello", "fr")

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_translate_html_preserves_structure(self, mock_model, mock_configure):
        """Test HTML structure preservation during translation."""
        # Setup mock
        mock_response = Mock()
        mock_response.text = "Translated heading"
        mock_instance = Mock()
        mock_instance.generate_content.return_value = mock_response
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")

        html_content = "<h1>Hello</h1><p>This is a test</p>"
        translated = translator.translate(html_content, "es", "en")

        # Check that HTML tags are preserved
        assert "<h1>" in translated
        assert "</h1>" in translated
        assert "<p>" in translated
        assert "</p>" in translated

        # Parse both to verify structure
        original_soup = BeautifulSoup(html_content, "html.parser")
        translated_soup = BeautifulSoup(translated, "html.parser")

        # Same tag structure
        assert [t.name for t in original_soup.find_all()] == [t.name for t in translated_soup.find_all()]

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_translate_html_preserves_attributes(self, mock_model, mock_configure):
        """Test that HTML attributes are preserved."""
        # Setup mock
        mock_response = Mock()
        mock_response.text = "Translated text"
        mock_instance = Mock()
        mock_instance.generate_content.return_value = mock_response
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")

        html_content = '<a href="https://example.com" class="link">Click here</a>'
        translated = translator.translate(html_content, "es", "en")

        # Check attributes are preserved
        assert 'href="https://example.com"' in translated
        assert 'class="link"' in translated

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_translate_html_skips_script_style(self, mock_model, mock_configure):
        """Test that script and style tags are not translated."""
        mock_instance = Mock()
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")

        html_content = """
        <div>
            <p>Hello world</p>
            <script>alert('test');</script>
            <style>.class { color: red; }</style>
        </div>
        """
        # Mock will only be called for the p tag text, not script/style
        mock_response = Mock()
        mock_response.text = "Hola mundo"
        mock_instance.generate_content.return_value = mock_response

        translated = translator.translate(html_content, "es", "en")

        # Script and style content should remain unchanged
        assert "alert('test');" in translated
        assert ".class { color: red; }" in translated

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_translate_batch(self, mock_model, mock_configure):
        """Test batch translation of multiple contents."""
        # Setup mock
        mock_response = Mock()
        mock_response.text = "Translated"
        mock_instance = Mock()
        mock_instance.generate_content.return_value = mock_response
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")

        contents = ["Hello", "World", "Test"]
        results = translator.translate_batch(contents, "es", "en")

        assert len(results) == 3
        assert all(isinstance(r, str) for r in results)

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_translate_batch_empty_list(self, mock_model, mock_configure):
        """Test batch translation with empty list."""
        mock_instance = Mock()
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")
        with pytest.raises(ValueError, match="Contents list cannot be empty"):
            translator.translate_batch([], "es")

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_translate_batch_unsupported_language(self, mock_model, mock_configure):
        """Test batch translation with unsupported language."""
        mock_instance = Mock()
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")
        with pytest.raises(ValueError, match="Unsupported target language"):
            translator.translate_batch(["Hello"], "fr")

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_detect_language(self, mock_model, mock_configure):
        """Test language detection."""
        # Setup mock
        mock_response = Mock()
        mock_response.text = "en"
        mock_instance = Mock()
        mock_instance.generate_content.return_value = mock_response
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")
        detected = translator.detect_language("Hello world")

        assert detected == "en"

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_detect_language_empty_text(self, mock_model, mock_configure):
        """Test language detection with empty text."""
        mock_instance = Mock()
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")
        detected = translator.detect_language("")

        assert detected == "unknown"

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_detect_language_unknown_response(self, mock_model, mock_configure):
        """Test language detection with unknown language response."""
        # Setup mock to return unknown language
        mock_response = Mock()
        mock_response.text = "xyz"
        mock_instance = Mock()
        mock_instance.generate_content.return_value = mock_response
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")
        detected = translator.detect_language("Some text")

        # Should default to "en" for unknown
        assert detected == "en"

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_translate_with_result(self, mock_model, mock_configure):
        """Test translate_with_result returns TranslationResult."""
        # Setup mock
        mock_response = Mock()
        mock_response.text = "Translated"
        mock_instance = Mock()
        mock_instance.generate_content.return_value = mock_response
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")
        result = translator.translate_with_result("Hello", "es", "en")

        assert isinstance(result, TranslationResult)
        assert result.original_text == "Hello"
        assert result.translated_text == "Translated"
        assert result.source_lang == "en"
        assert result.target_lang == "es"
        assert isinstance(result.translated_at, datetime)

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    @patch('time.sleep')
    def test_rate_limiting_during_translation(self, mock_sleep, mock_model, mock_configure):
        """Test that rate limiting is applied during translation."""
        # Setup mock
        mock_response = Mock()
        mock_response.text = "Translated"
        mock_instance = Mock()
        mock_instance.generate_content.return_value = mock_response
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")
        translator.rate_limiter = RateLimiter(calls_per_minute=1)

        # First call
        translator.translate("Hello", "es", "en")

        # Second call should trigger rate limiting
        translator.translate("World", "es", "en")

        # Verify rate limiter was called (timestamp tracking)
        assert len(translator.rate_limiter.call_timestamps) >= 1


class TestSupportedLanguages:
    """Test translation for all supported languages."""

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_translate_to_korean(self, mock_model, mock_configure):
        """Test translation to Korean."""
        mock_response = Mock()
        mock_response.text = "안녕하세요"
        mock_instance = Mock()
        mock_instance.generate_content.return_value = mock_response
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")
        result = translator.translate("Hello", "ko", "en")

        assert result == "안녕하세요"

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_translate_to_japanese(self, mock_model, mock_configure):
        """Test translation to Japanese."""
        mock_response = Mock()
        mock_response.text = "こんにちは"
        mock_instance = Mock()
        mock_instance.generate_content.return_value = mock_response
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")
        result = translator.translate("Hello", "ja", "en")

        assert result == "こんにちは"

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_translate_to_spanish(self, mock_model, mock_configure):
        """Test translation to Spanish."""
        mock_response = Mock()
        mock_response.text = "Hola"
        mock_instance = Mock()
        mock_instance.generate_content.return_value = mock_response
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")
        result = translator.translate("Hello", "es", "en")

        assert result == "Hola"

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_translate_from_korean_to_english(self, mock_model, mock_configure):
        """Test translation from Korean to English."""
        mock_response = Mock()
        mock_response.text = "Hello"
        mock_instance = Mock()
        mock_instance.generate_content.return_value = mock_response
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")
        result = translator.translate("안녕하세요", "en", "ko")

        assert result == "Hello"


class TestHTMLPreservation:
    """Test HTML structure preservation in detail."""

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_nested_html_structure(self, mock_model, mock_configure):
        """Test translation preserves nested HTML structure."""
        mock_response = Mock()
        mock_response.text = "Translated"
        mock_instance = Mock()
        mock_instance.generate_content.return_value = mock_response
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")

        html = """
        <div class="container">
            <h1>Title</h1>
            <div class="content">
                <p>Paragraph 1</p>
                <ul>
                    <li>Item 1</li>
                    <li>Item 2</li>
                </ul>
            </div>
        </div>
        """
        translated = translator.translate(html, "es", "en")

        # Verify all tags are present
        assert "<div" in translated
        assert "<h1>" in translated
        assert "<p>" in translated
        assert "<ul>" in translated
        assert "<li>" in translated
        assert 'class="container"' in translated
        assert 'class="content"' in translated

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_html_with_links(self, mock_model, mock_configure):
        """Test that links and their attributes are preserved."""
        mock_response = Mock()
        mock_response.text = "Enlace traducido"
        mock_instance = Mock()
        mock_instance.generate_content.return_value = mock_response
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")

        html = '<a href="https://example.com/page" target="_blank" rel="noopener">Click here</a>'
        translated = translator.translate(html, "es", "en")

        # Verify link attributes
        assert 'href="https://example.com/page"' in translated
        assert 'target="_blank"' in translated
        assert 'rel="noopener"' in translated
        assert "<a " in translated  # Opening tag with attributes

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_html_with_images(self, mock_model, mock_configure):
        """Test that image tags and attributes are preserved."""
        mock_response = Mock()
        mock_response.text = "Texto alternativo"
        mock_instance = Mock()
        mock_instance.generate_content.return_value = mock_response
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")

        html = '<img src="image.jpg" alt="Description" class="responsive-image" />'
        translated = translator.translate(html, "es", "en")

        # Verify img attributes
        assert 'src="image.jpg"' in translated
        assert 'alt="Description"' in translated  # alt might be translated
        assert 'class="responsive-image"' in translated
        assert "<img" in translated

    @patch('src.translation.translator.genai.configure')
    @patch('src.translation.translator.genai.GenerativeModel')
    def test_html_with_tables(self, mock_model, mock_configure):
        """Test that table structure is preserved."""
        mock_response = Mock()
        mock_response.text = "Celda"
        mock_instance = Mock()
        mock_instance.generate_content.return_value = mock_response
        mock_model.return_value = mock_instance

        translator = Translator(api_key="test-key")

        html = """
        <table>
            <thead>
                <tr>
                    <th>Header 1</th>
                    <th>Header 2</th>
                </tr>
            </thead>
            <tbody>
                <tr>
                    <td>Data 1</td>
                    <td>Data 2</td>
                </tr>
            </tbody>
        </table>
        """
        translated = translator.translate(html, "es", "en")

        # Verify table structure
        assert "<table>" in translated
        assert "<thead>" in translated
        assert "<tbody>" in translated
        assert "<tr>" in translated
        assert "<th>" in translated
        assert "<td>" in translated


@pytest.fixture
def translator():
    """Fixture providing a Translator instance with mocked API."""
    with patch('src.translation.translator.genai.configure'), \
         patch('src.translation.translator.genai.GenerativeModel') as mock_model:
        mock_instance = Mock()
        mock_model.return_value = mock_instance
        yield Translator(api_key="test-api-key")


@pytest.fixture
def mock_translation_response():
    """Fixture providing a mocked translation response."""
    mock_response = Mock()
    mock_response.text = "Translated text"
    return mock_response
