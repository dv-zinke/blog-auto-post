"""Tests for pipeline orchestration module."""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta
from google.generativeai.types import GenerateContentResponse

from src.pipeline.runner import PipelineRunner, PipelineResult
from src.content.generator import Article
from src.images.generator import ImageResult
from src.publisher.blogger import PublishResult


@pytest.fixture
def mock_config():
    """Create a mock Config object."""
    config = Mock()
    config.gemini_api_key = "test-gemini-key"
    config.blogger_client_id = "test-client-id"
    config.blogger_client_secret = "test-client-secret"
    config.blogger_refresh_token = "test-refresh-token"
    config.blog_id = "123456789"
    config.booking_affiliate_id = "test-booking-id"
    config.agoda_affiliate_id = "test-agoda-id"
    config.unsplash_access_key = "test-unsplash-key"
    config.posts_per_run = 5
    config.log_level = "INFO"
    return config


@pytest.fixture
def mock_article():
    """Create a mock Article object."""
    return Article(
        title="Best Hotels in Paris",
        content="<h1>Best Hotels in Paris</h1><p>Content here...</p>",
        keyword="best hotels in Paris",
        language="en",
        word_count=1500,
        generated_at=datetime.now(),
    )


@pytest.fixture
def mock_image_result():
    """Create a mock ImageResult object."""
    return ImageResult(
        url="https://example.com/image.jpg",
        local_path="/static/images/image.jpg",
        source="unsplash",
        keyword="best hotels in Paris",
        width=1200,
        height=800,
    )


@pytest.fixture
def mock_publish_result():
    """Create a mock PublishResult object."""
    return PublishResult(
        url="https://blog.example.com/post/123",
        post_id="123",
        title="Best Hotels in Paris",
        published_at=datetime.now(),
        success=True,
        error_message=None,
    )


class TestPipelineResult:
    """Test PipelineResult dataclass."""

    def test_pipeline_result_creation(self):
        """Test creating a PipelineResult."""
        start = datetime.now()
        end = start + timedelta(seconds=10)

        result = PipelineResult(
            posts_published=5,
            posts_failed=0,
            keywords_used=["keyword1", "keyword2"],
            errors=[],
            duration=10.0,
            start_time=start,
            end_time=end,
            dry_run=False,
        )

        assert result.posts_published == 5
        assert result.posts_failed == 0
        assert len(result.keywords_used) == 2
        assert result.duration == 10.0
        assert result.dry_run is False

    def test_pipeline_result_to_dict(self):
        """Test converting PipelineResult to dictionary."""
        start = datetime.now()
        end = start + timedelta(seconds=10)

        result = PipelineResult(
            posts_published=3,
            posts_failed=1,
            keywords_used=["keyword1"],
            errors=["Test error"],
            duration=10.0,
            start_time=start,
            end_time=end,
            dry_run=True,
        )

        result_dict = result.to_dict()

        assert result_dict["posts_published"] == 3
        assert result_dict["posts_failed"] == 1
        assert result_dict["keywords_used"] == ["keyword1"]
        assert result_dict["errors"] == ["Test error"]
        assert result_dict["duration"] == 10.0
        assert result_dict["dry_run"] is True
        assert "start_time" in result_dict
        assert "end_time" in result_dict

    def test_pipeline_result_str_success(self):
        """Test string representation for successful result."""
        start = datetime.now()
        end = start + timedelta(seconds=10)

        result = PipelineResult(
            posts_published=5,
            posts_failed=0,
            keywords_used=[],
            errors=[],
            duration=10.0,
            start_time=start,
            end_time=end,
            dry_run=False,
        )

        result_str = str(result)
        assert "5 posts published" in result_str
        assert "10.00s" in result_str

    def test_pipeline_result_str_with_failures(self):
        """Test string representation with failures."""
        start = datetime.now()
        end = start + timedelta(seconds=10)

        result = PipelineResult(
            posts_published=3,
            posts_failed=2,
            keywords_used=[],
            errors=[],
            duration=10.0,
            start_time=start,
            end_time=end,
            dry_run=False,
        )

        result_str = str(result)
        assert "3 published" in result_str
        assert "2 failed" in result_str


class TestPipelineRunner:
    """Test PipelineRunner class."""

    @patch("src.pipeline.runner.KeywordResearcher")
    @patch("src.pipeline.runner.ContentGenerator")
    @patch("src.pipeline.runner.AffiliateLinkInjector")
    @patch("src.pipeline.runner.ImageGenerator")
    @patch("src.pipeline.runner.Translator")
    @patch("src.pipeline.runner.BloggerPublisher")
    def test_initialization(
        self,
        mock_publisher_class,
        mock_translator_class,
        mock_image_gen_class,
        mock_enricher_class,
        mock_generator_class,
        mock_researcher_class,
        mock_config,
    ):
        """Test PipelineRunner initialization."""
        runner = PipelineRunner(config=mock_config)

        assert runner.config == mock_config
        assert runner.keyword_researcher is not None
        assert runner.content_generator is not None
        assert runner.enricher is not None
        assert runner.image_generator is not None
        assert runner.translator is not None
        assert runner.publisher is not None

    def test_initialization_fails_without_config(self):
        """Test that initialization fails without config."""
        with pytest.raises(ValueError, match="Config is required"):
            PipelineRunner(config=None)

    @patch("src.pipeline.runner.KeywordResearcher")
    @patch("src.pipeline.runner.ContentGenerator")
    @patch("src.pipeline.runner.AffiliateLinkInjector")
    @patch("src.pipeline.runner.ImageGenerator")
    @patch("src.pipeline.runner.Translator")
    @patch("src.pipeline.runner.BloggerPublisher")
    def test_run_with_defaults(
        self,
        mock_publisher_class,
        mock_translator_class,
        mock_image_gen_class,
        mock_enricher_class,
        mock_generator_class,
        mock_researcher_class,
        mock_config,
        mock_article,
        mock_image_result,
        mock_publish_result,
    ):
        """Test running pipeline with default parameters."""
        # Setup mocks
        mock_keyword = Mock()
        mock_keyword.term = "best hotels in Paris"

        mock_researcher = Mock()
        mock_researcher.fetch_trending_keywords.return_value = [mock_keyword]
        mock_researcher_class.return_value = mock_researcher

        mock_generator = Mock()
        mock_generator.generate_article.return_value = mock_article
        mock_generator_class.return_value = mock_generator

        mock_enricher = Mock()
        mock_enricher.inject_affiliate_links.return_value = mock_article.content
        mock_enricher_class.return_value = mock_enricher

        mock_image_gen = Mock()
        mock_image_gen.generate_image.return_value = mock_image_result
        mock_image_gen_class.return_value = mock_image_gen

        mock_translator = Mock()
        mock_translator_class.return_value = mock_translator

        mock_publisher = Mock()
        mock_publisher.publish_post.return_value = mock_publish_result
        mock_publisher_class.return_value = mock_publisher

        # Run pipeline
        runner = PipelineRunner(config=mock_config)
        result = runner.run()

        # Verify result
        assert isinstance(result, PipelineResult)
        assert result.posts_published == 1  # 1 keyword, 1 language (en)
        assert result.posts_failed == 0
        assert len(result.keywords_used) == 1
        assert result.keywords_used[0] == "best hotels in Paris"
        assert result.dry_run is False
        assert result.duration > 0

        # Verify pipeline stages were called
        mock_researcher.fetch_trending_keywords.assert_called_once()
        mock_generator.generate_article.assert_called_once()
        mock_enricher.inject_affiliate_links.assert_called_once()
        mock_image_gen.generate_image.assert_called_once()
        mock_publisher.publish_post.assert_called_once()

    @patch("src.pipeline.runner.KeywordResearcher")
    @patch("src.pipeline.runner.ContentGenerator")
    @patch("src.pipeline.runner.AffiliateLinkInjector")
    @patch("src.pipeline.runner.ImageGenerator")
    @patch("src.pipeline.runner.Translator")
    @patch("src.pipeline.runner.BloggerPublisher")
    def test_run_with_multiple_posts(
        self,
        mock_publisher_class,
        mock_translator_class,
        mock_image_gen_class,
        mock_enricher_class,
        mock_generator_class,
        mock_researcher_class,
        mock_config,
        mock_article,
        mock_image_result,
        mock_publish_result,
    ):
        """Test running pipeline with multiple posts."""
        # Setup mocks
        keywords = [Mock(term=f"keyword {i}") for i in range(3)]

        mock_researcher = Mock()
        mock_researcher.fetch_trending_keywords.return_value = keywords
        mock_researcher_class.return_value = mock_researcher

        mock_generator = Mock()
        mock_generator.generate_article.return_value = mock_article
        mock_generator_class.return_value = mock_generator

        mock_enricher = Mock()
        mock_enricher.inject_affiliate_links.return_value = mock_article.content
        mock_enricher_class.return_value = mock_enricher

        mock_image_gen = Mock()
        mock_image_gen.generate_image.return_value = mock_image_result
        mock_image_gen_class.return_value = mock_image_gen

        mock_translator = Mock()
        mock_translator_class.return_value = mock_translator

        mock_publisher = Mock()
        mock_publisher.publish_post.return_value = mock_publish_result
        mock_publisher_class.return_value = mock_publisher

        # Run pipeline
        runner = PipelineRunner(config=mock_config)
        result = runner.run(posts_count=3)

        # Verify result
        assert result.posts_published == 3
        assert result.posts_failed == 0
        assert len(result.keywords_used) == 3
        assert mock_generator.generate_article.call_count == 3

    @patch("src.pipeline.runner.KeywordResearcher")
    @patch("src.pipeline.runner.ContentGenerator")
    @patch("src.pipeline.runner.AffiliateLinkInjector")
    @patch("src.pipeline.runner.ImageGenerator")
    @patch("src.pipeline.runner.Translator")
    @patch("src.pipeline.runner.BloggerPublisher")
    def test_run_dry_run_mode(
        self,
        mock_publisher_class,
        mock_translator_class,
        mock_image_gen_class,
        mock_enricher_class,
        mock_generator_class,
        mock_researcher_class,
        mock_config,
        mock_article,
        mock_image_result,
    ):
        """Test running pipeline in dry_run mode."""
        # Setup mocks
        mock_keyword = Mock(term="test keyword")

        mock_researcher = Mock()
        mock_researcher.fetch_trending_keywords.return_value = [mock_keyword]
        mock_researcher_class.return_value = mock_researcher

        mock_generator = Mock()
        mock_generator.generate_article.return_value = mock_article
        mock_generator_class.return_value = mock_generator

        mock_enricher = Mock()
        mock_enricher.inject_affiliate_links.return_value = mock_article.content
        mock_enricher_class.return_value = mock_enricher

        mock_image_gen = Mock()
        mock_image_gen.generate_image.return_value = mock_image_result
        mock_image_gen_class.return_value = mock_image_gen

        mock_translator = Mock()
        mock_translator_class.return_value = mock_translator

        mock_publisher = Mock()
        mock_publisher.publish_post.return_value = PublishResult(
            url="https://blog.example.com/dry-run/123",
            post_id="dry-run-123",
            title="Test",
            published_at=datetime.now(),
            success=True,
            error_message=None,
        )
        mock_publisher_class.return_value = mock_publisher

        # Run pipeline in dry_run mode
        runner = PipelineRunner(config=mock_config)
        result = runner.run(dry_run=True)

        # Verify dry_run was passed to publisher
        assert result.dry_run is True
        mock_publisher.publish_post.assert_called_once()
        call_kwargs = mock_publisher.publish_post.call_args[1]
        assert call_kwargs["dry_run"] is True

    @patch("src.pipeline.runner.KeywordResearcher")
    @patch("src.pipeline.runner.ContentGenerator")
    @patch("src.pipeline.runner.AffiliateLinkInjector")
    @patch("src.pipeline.runner.ImageGenerator")
    @patch("src.pipeline.runner.Translator")
    @patch("src.pipeline.runner.BloggerPublisher")
    def test_run_with_multiple_languages(
        self,
        mock_publisher_class,
        mock_translator_class,
        mock_image_gen_class,
        mock_enricher_class,
        mock_generator_class,
        mock_researcher_class,
        mock_config,
        mock_article,
        mock_image_result,
        mock_publish_result,
    ):
        """Test running pipeline with multiple languages."""
        # Setup mocks
        mock_keyword = Mock(term="test keyword")

        mock_researcher = Mock()
        mock_researcher.fetch_trending_keywords.return_value = [mock_keyword]
        mock_researcher_class.return_value = mock_researcher

        mock_generator = Mock()
        mock_generator.generate_article.return_value = mock_article
        mock_generator_class.return_value = mock_generator

        mock_enricher = Mock()
        mock_enricher.inject_affiliate_links.return_value = mock_article.content
        mock_enricher_class.return_value = mock_enricher

        mock_image_gen = Mock()
        mock_image_gen.generate_image.return_value = mock_image_result
        mock_image_gen_class.return_value = mock_image_gen

        mock_translator = Mock()
        mock_translator.translate.return_value = "<p>Translated content</p>"
        mock_translator_class.return_value = mock_translator

        mock_publisher = Mock()
        mock_publisher.publish_post.return_value = mock_publish_result
        mock_publisher_class.return_value = mock_publisher

        # Run pipeline with multiple languages
        runner = PipelineRunner(config=mock_config)
        result = runner.run(languages=["en", "ko", "ja"])

        # Verify results
        assert result.posts_published == 3  # 1 keyword * 3 languages
        assert mock_translator.translate.call_count == 2  # ko and ja (not en)
        assert mock_publisher.publish_post.call_count == 3

    @patch("src.pipeline.runner.KeywordResearcher")
    @patch("src.pipeline.runner.ContentGenerator")
    @patch("src.pipeline.runner.AffiliateLinkInjector")
    @patch("src.pipeline.runner.ImageGenerator")
    @patch("src.pipeline.runner.Translator")
    @patch("src.pipeline.runner.BloggerPublisher")
    def test_run_with_publishing_errors(
        self,
        mock_publisher_class,
        mock_translator_class,
        mock_image_gen_class,
        mock_enricher_class,
        mock_generator_class,
        mock_researcher_class,
        mock_config,
        mock_article,
        mock_image_result,
    ):
        """Test pipeline handles publishing errors gracefully."""
        # Setup mocks
        mock_keyword = Mock(term="test keyword")

        mock_researcher = Mock()
        mock_researcher.fetch_trending_keywords.return_value = [mock_keyword]
        mock_researcher_class.return_value = mock_researcher

        mock_generator = Mock()
        mock_generator.generate_article.return_value = mock_article
        mock_generator_class.return_value = mock_generator

        mock_enricher = Mock()
        mock_enricher.inject_affiliate_links.return_value = mock_article.content
        mock_enricher_class.return_value = mock_enricher

        mock_image_gen = Mock()
        mock_image_gen.generate_image.return_value = mock_image_result
        mock_image_gen_class.return_value = mock_image_gen

        mock_translator = Mock()
        mock_translator_class.return_value = mock_translator

        # Simulate publishing failure
        mock_publisher = Mock()
        mock_publisher.publish_post.return_value = PublishResult(
            url=None,
            post_id=None,
            title="Test",
            published_at=None,
            success=False,
            error_message="Publishing failed",
        )
        mock_publisher_class.return_value = mock_publisher

        # Run pipeline
        runner = PipelineRunner(config=mock_config)
        result = runner.run()

        # Verify error handling
        assert result.posts_published == 0
        assert result.posts_failed == 1
        assert len(result.errors) == 1
        assert "Failed to publish" in result.errors[0]

    @patch("src.pipeline.runner.KeywordResearcher")
    @patch("src.pipeline.runner.ContentGenerator")
    @patch("src.pipeline.runner.AffiliateLinkInjector")
    @patch("src.pipeline.runner.ImageGenerator")
    @patch("src.pipeline.runner.Translator")
    @patch("src.pipeline.runner.BloggerPublisher")
    def test_run_with_keyword_research_failure(
        self,
        mock_publisher_class,
        mock_translator_class,
        mock_image_gen_class,
        mock_enricher_class,
        mock_generator_class,
        mock_researcher_class,
        mock_config,
        mock_article,
        mock_image_result,
        mock_publish_result,
    ):
        """Test pipeline handles keyword research failure gracefully."""
        # Setup mocks - keyword research fails
        mock_researcher = Mock()
        mock_researcher.fetch_trending_keywords.side_effect = Exception("API Error")
        mock_researcher_class.return_value = mock_researcher

        mock_generator = Mock()
        mock_generator.generate_article.return_value = mock_article
        mock_generator_class.return_value = mock_generator

        mock_enricher = Mock()
        mock_enricher.inject_affiliate_links.return_value = mock_article.content
        mock_enricher_class.return_value = mock_enricher

        mock_image_gen = Mock()
        mock_image_gen.generate_image.return_value = mock_image_result
        mock_image_gen_class.return_value = mock_image_gen

        mock_translator = Mock()
        mock_translator_class.return_value = mock_translator

        mock_publisher = Mock()
        mock_publisher.publish_post.return_value = mock_publish_result
        mock_publisher_class.return_value = mock_publisher

        # Run pipeline
        runner = PipelineRunner(config=mock_config)
        result = runner.run(posts_count=2)

        # Verify fallback behavior
        assert result.posts_published == 2  # Should use fallback keywords
        assert len(result.keywords_used) == 2
        assert len(result.errors) == 1
        assert "Failed to fetch keywords" in result.errors[0]

    def test_run_validates_posts_count(self, mock_config):
        """Test that run validates posts_count parameter."""
        runner = PipelineRunner(config=mock_config)

        with pytest.raises(ValueError, match="posts_count must be at least 1"):
            runner.run(posts_count=0)

        with pytest.raises(ValueError, match="posts_count must be at least 1"):
            runner.run(posts_count=-1)

    def test_run_validates_languages(self, mock_config):
        """Test that run validates languages parameter."""
        runner = PipelineRunner(config=mock_config)

        with pytest.raises(ValueError, match="languages cannot be empty"):
            runner.run(languages=[])

    @patch("src.pipeline.runner.ContentGenerator")
    @patch("src.pipeline.runner.AffiliateLinkInjector")
    @patch("src.pipeline.runner.ImageGenerator")
    @patch("src.pipeline.runner.Translator")
    @patch("src.pipeline.runner.BloggerPublisher")
    def test_run_single_post_success(
        self,
        mock_publisher_class,
        mock_translator_class,
        mock_image_gen_class,
        mock_enricher_class,
        mock_generator_class,
        mock_config,
        mock_article,
        mock_image_result,
        mock_publish_result,
    ):
        """Test run_single_post method."""
        # Setup mocks
        mock_generator = Mock()
        mock_generator.generate_article.return_value = mock_article
        mock_generator_class.return_value = mock_generator

        mock_enricher = Mock()
        mock_enricher.inject_affiliate_links.return_value = mock_article.content
        mock_enricher_class.return_value = mock_enricher

        mock_image_gen = Mock()
        mock_image_gen.generate_image.return_value = mock_image_result
        mock_image_gen_class.return_value = mock_image_gen

        mock_translator = Mock()
        mock_translator_class.return_value = mock_translator

        mock_publisher = Mock()
        mock_publisher.publish_post.return_value = mock_publish_result
        mock_publisher_class.return_value = mock_publisher

        # Run single post
        runner = PipelineRunner(config=mock_config)
        result = runner.run_single_post(keyword="test keyword", language="en")

        # Verify result
        assert isinstance(result, PublishResult)
        assert result.success is True
        assert result.url == "https://blog.example.com/post/123"

        # Verify pipeline stages
        mock_generator.generate_article.assert_called_once_with(
            keyword="test keyword", language="en"
        )
        mock_enricher.inject_affiliate_links.assert_called_once()
        mock_image_gen.generate_image.assert_called_once_with("test keyword")
        mock_publisher.publish_post.assert_called_once()

    @patch("src.pipeline.runner.ContentGenerator")
    @patch("src.pipeline.runner.AffiliateLinkInjector")
    @patch("src.pipeline.runner.ImageGenerator")
    @patch("src.pipeline.runner.Translator")
    @patch("src.pipeline.runner.BloggerPublisher")
    def test_run_single_post_with_translation(
        self,
        mock_publisher_class,
        mock_translator_class,
        mock_image_gen_class,
        mock_enricher_class,
        mock_generator_class,
        mock_config,
        mock_article,
        mock_image_result,
        mock_publish_result,
    ):
        """Test run_single_post with translation."""
        # Setup mocks
        mock_generator = Mock()
        mock_generator.generate_article.return_value = mock_article
        mock_generator_class.return_value = mock_generator

        mock_enricher = Mock()
        mock_enricher.inject_affiliate_links.return_value = mock_article.content
        mock_enricher_class.return_value = mock_enricher

        mock_image_gen = Mock()
        mock_image_gen.generate_image.return_value = mock_image_result
        mock_image_gen_class.return_value = mock_image_gen

        mock_translator = Mock()
        mock_translator.translate.return_value = "<p>Translated</p>"
        mock_translator_class.return_value = mock_translator

        mock_publisher = Mock()
        mock_publisher.publish_post.return_value = mock_publish_result
        mock_publisher_class.return_value = mock_publisher

        # Run single post with translation
        runner = PipelineRunner(config=mock_config)
        result = runner.run_single_post(keyword="test keyword", language="ko")

        # Verify translation was called
        mock_translator.translate.assert_called_once_with(
            mock_article.content, target_lang="ko", source_lang="en"
        )
        assert result.success is True

    def test_run_single_post_validates_keyword(self, mock_config):
        """Test that run_single_post validates keyword parameter."""
        runner = PipelineRunner(config=mock_config)

        with pytest.raises(ValueError, match="Keyword cannot be empty"):
            runner.run_single_post(keyword="")

        with pytest.raises(ValueError, match="Keyword cannot be empty"):
            runner.run_single_post(keyword="   ")

    @patch("src.pipeline.runner.ContentGenerator")
    @patch("src.pipeline.runner.AffiliateLinkInjector")
    @patch("src.pipeline.runner.ImageGenerator")
    @patch("src.pipeline.runner.Translator")
    @patch("src.pipeline.runner.BloggerPublisher")
    def test_run_single_post_handles_errors(
        self,
        mock_publisher_class,
        mock_translator_class,
        mock_image_gen_class,
        mock_enricher_class,
        mock_generator_class,
        mock_config,
    ):
        """Test run_single_post handles errors gracefully."""
        # Setup mocks - generator fails
        mock_generator = Mock()
        mock_generator.generate_article.side_effect = Exception("Generation failed")
        mock_generator_class.return_value = mock_generator

        mock_enricher = Mock()
        mock_enricher_class.return_value = mock_enricher

        mock_image_gen = Mock()
        mock_image_gen_class.return_value = mock_image_gen

        mock_translator = Mock()
        mock_translator_class.return_value = mock_translator

        mock_publisher = Mock()
        mock_publisher_class.return_value = mock_publisher

        # Run single post
        runner = PipelineRunner(config=mock_config)
        result = runner.run_single_post(keyword="test keyword")

        # Verify error handling
        assert isinstance(result, PublishResult)
        assert result.success is False
        assert "Generation failed" in result.error_message
