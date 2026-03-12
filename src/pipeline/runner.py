"""Pipeline orchestration for blog content generation and publishing.

This module provides the PipelineRunner class that orchestrates all stages
of the blog content pipeline:
1. SEO Keyword Research
2. Content Generation
3. Content Enrichment + Affiliate Links
4. Image Generation
5. Translation
6. Blogger Publishing
"""

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional, List

from src.config import Config
from src.seo.keyword_researcher import KeywordResearcher, Keyword
from src.content.generator import ContentGenerator, Article
from src.content.enricher import AffiliateLinkInjector
from src.images.generator import ImageGenerator, ImageResult
from src.translation.translator import Translator
from src.publisher.blogger import BloggerPublisher, PublishResult

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    """Result of a pipeline execution.

    Attributes:
        posts_published: Number of posts successfully published
        posts_failed: Number of posts that failed to publish
        keywords_used: List of keywords used in this run
        errors: List of error messages encountered during the pipeline
        duration: Total duration of the pipeline execution in seconds
        start_time: When the pipeline started
        end_time: When the pipeline completed
        dry_run: Whether this was a dry run (no actual publishing)
    """

    posts_published: int
    posts_failed: int
    keywords_used: List[str]
    errors: List[str]
    duration: float
    start_time: datetime
    end_time: datetime
    dry_run: bool

    def to_dict(self) -> dict:
        """Convert pipeline result to dictionary."""
        return {
            "posts_published": self.posts_published,
            "posts_failed": self.posts_failed,
            "keywords_used": self.keywords_used,
            "errors": self.errors,
            "duration": self.duration,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat(),
            "dry_run": self.dry_run,
        }

    def __str__(self) -> str:
        if self.posts_failed == 0:
            return f"Pipeline completed: {self.posts_published} posts published in {self.duration:.2f}s"
        return f"Pipeline completed: {self.posts_published} published, {self.posts_failed} failed in {self.duration:.2f}s"


class PipelineRunner:
    """Orchestrates the complete blog content pipeline.

    This class coordinates all stages of content creation from keyword
    research through publishing, with proper error handling and logging.
    """

    def __init__(self, config: Config):
        """Initialize the pipeline runner.

        Args:
            config: Validated Config object with all required settings

        Raises:
            ValueError: If config is None or invalid
        """
        if not config:
            raise ValueError("Config is required")

        self.config = config

        # Initialize all pipeline components
        self.keyword_researcher = KeywordResearcher()
        self.content_generator = ContentGenerator(
            api_key=config.gemini_api_key, config_obj=config
        )
        self.enricher = AffiliateLinkInjector(
            booking_affiliate_id=config.booking_affiliate_id,
            agoda_affiliate_id=config.agoda_affiliate_id,
        )
        self.image_generator = ImageGenerator(
            unsplash_access_key=config.unsplash_access_key,
            gemini_api_key=config.gemini_api_key,
        )
        self.translator = Translator(api_key=config.gemini_api_key)
        self.publisher = BloggerPublisher(
            client_id=config.blogger_client_id,
            client_secret=config.blogger_client_secret,
            refresh_token=config.blogger_refresh_token,
            blog_id=config.blog_id,
        )

        logger.info("PipelineRunner initialized with all components")

    def _log_stage(self, stage_name: str, message: str) -> None:
        """Log a pipeline stage message.

        Args:
            stage_name: Name of the pipeline stage
            message: Log message
        """
        logger.info(f"[{stage_name}] {message}")

    def _log_stage_error(self, stage_name: str, error: str) -> None:
        """Log a pipeline stage error.

        Args:
            stage_name: Name of the pipeline stage
            error: Error message
        """
        logger.error(f"[{stage_name}] {error}")

    def run(
        self,
        posts_count: Optional[int] = None,
        languages: Optional[List[str]] = None,
        dry_run: bool = False
    ) -> PipelineResult:
        """Run the complete content pipeline.

        Executes all pipeline stages:
        1. SEO Keyword Research
        2. Content Generation
        3. Content Enrichment + Affiliate Links
        4. Image Generation
        5. Translation
        6. Blogger Publishing

        Args:
            posts_count: Number of posts to generate (default: from config)
            languages: List of language codes (default: ["en"])
            dry_run: If True, skip actual publishing

        Returns:
            PipelineResult with execution statistics

        Raises:
            ValueError: If posts_count or languages are invalid
        """
        start_time = datetime.now()
        errors = []

        # Set defaults
        if posts_count is None:
            posts_count = self.config.posts_per_run

        if languages is None:
            languages = ["en"]

        # Validate inputs
        if posts_count < 1:
            raise ValueError("posts_count must be at least 1")

        if not languages:
            raise ValueError("languages cannot be empty")

        logger.info(
            f"Starting pipeline: {posts_count} posts, languages: {languages}, "
            f"dry_run: {dry_run}"
        )

        keywords_used = []
        posts_published = 0
        posts_failed = 0

        try:
            # Stage 1: SEO Keyword Research
            stage = "Keyword Research"
            self._log_stage(stage, "Fetching trending keywords...")
            stage_start = time.time()

            try:
                keywords = self.keyword_researcher.fetch_trending_keywords(
                    niche="travel hotels", count=posts_count
                )
                keywords_used = [k.term for k in keywords]
                self._log_stage(
                    stage,
                    f"Found {len(keywords)} keywords in {time.time() - stage_start:.2f}s"
                )
            except Exception as e:
                error_msg = f"Failed to fetch keywords: {e}"
                self._log_stage_error(stage, error_msg)
                errors.append(error_msg)
                # Continue with fallback keywords
                keywords_used = [
                    f"travel destination {i+1}" for i in range(posts_count)
                ]

            # Stage 2-6: Process each keyword
            for i, keyword in enumerate(keywords_used[:posts_count], 1):
                self._log_stage("Pipeline", f"Processing post {i}/{posts_count}: {keyword}")

                try:
                    # Stage 2: Content Generation
                    stage = "Content Generation"
                    self._log_stage(stage, f"Generating article for '{keyword}'...")
                    stage_start = time.time()

                    article = self.content_generator.generate_article(
                        keyword=keyword, language="en"
                    )
                    self._log_stage(
                        stage, f"Generated {article.word_count} words in {time.time() - stage_start:.2f}s"
                    )

                    # Stage 3: Content Enrichment + Affiliate Links
                    stage = "Content Enrichment"
                    self._log_stage(stage, "Injecting affiliate links...")
                    stage_start = time.time()

                    enriched_content = self.enricher.inject_affiliate_links(
                        article.content
                    )
                    self._log_stage(
                        stage, f"Enriched content in {time.time() - stage_start:.2f}s"
                    )

                    # Stage 4: Image Generation
                    stage = "Image Generation"
                    self._log_stage(stage, f"Generating image for '{keyword}'...")
                    stage_start = time.time()

                    image_result = self.image_generator.generate_image(keyword)
                    self._log_stage(
                        stage, f"Image generated in {time.time() - stage_start:.2f}s"
                    )

                    # Stage 5: Translation (for each target language)
                    stage = "Translation"
                    translated_articles = []

                    for lang in languages:
                        if lang == "en":
                            # Original English article
                            translated_articles.append((lang, enriched_content, image_result))
                        else:
                            self._log_stage(stage, f"Translating to {lang}...")
                            stage_start = time.time()

                            translated_content = self.translator.translate(
                                enriched_content, target_lang=lang, source_lang="en"
                            )
                            translated_articles.append((lang, translated_content, image_result))

                            self._log_stage(
                                stage,
                                f"Translated to {lang} in {time.time() - stage_start:.2f}s"
                            )

                    # Stage 6: Blogger Publishing (for each translated article)
                    stage = "Publishing"
                    for lang, content, image in translated_articles:
                        try:
                            self._log_stage(
                                stage, f"Publishing {lang} version of '{article.title}'..."
                            )
                            stage_start = time.time()

                            # Prepare labels
                            labels = [
                                "travel",
                                "hotels",
                                keyword,
                            ]
                            if lang != "en":
                                labels.append(f"{lang}-translation")

                            # Prepare images
                            images = None
                            if image and image.local_path:
                                images = [image.local_path]
                            elif image and image.url:
                                images = [image.url]

                            # Publish
                            result = self.publisher.publish_post(
                                title=article.title,
                                content=content,
                                labels=labels,
                                images=images,
                                dry_run=dry_run,
                            )

                            if result.success:
                                posts_published += 1
                                self._log_stage(
                                    stage,
                                    f"Published successfully in {time.time() - stage_start:.2f}s: "
                                    f"{result.url}",
                                )
                            else:
                                posts_failed += 1
                                error_msg = (
                                    f"Failed to publish {lang} version: {result.error_message}"
                                )
                                self._log_stage_error(stage, error_msg)
                                errors.append(error_msg)

                        except Exception as e:
                            posts_failed += 1
                            error_msg = f"Error publishing {lang} version: {e}"
                            self._log_stage_error(stage, error_msg)
                            errors.append(error_msg)

                except Exception as e:
                    posts_failed += 1
                    error_msg = f"Failed to process keyword '{keyword}': {e}"
                    self._log_stage_error("Pipeline", error_msg)
                    errors.append(error_msg)
                    # Continue to next keyword

        except Exception as e:
            error_msg = f"Pipeline error: {e}"
            logger.error(error_msg)
            errors.append(error_msg)

        # Calculate final results
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()

        result = PipelineResult(
            posts_published=posts_published,
            posts_failed=posts_failed,
            keywords_used=keywords_used,
            errors=errors,
            duration=duration,
            start_time=start_time,
            end_time=end_time,
            dry_run=dry_run,
        )

        logger.info(
            f"Pipeline complete: {posts_published} published, {posts_failed} failed, "
            f"{duration:.2f}s total"
        )

        return result

    def run_single_post(
        self,
        keyword: str,
        language: str = "en",
        dry_run: bool = False
    ) -> PublishResult:
        """Run the pipeline for a single post.

        Convenience method to generate and publish a single post.

        Args:
            keyword: SEO keyword for the post
            language: Target language code
            dry_run: If True, skip actual publishing

        Returns:
            PublishResult from the publisher

        Raises:
            ValueError: If keyword is empty
        """
        if not keyword or not keyword.strip():
            raise ValueError("Keyword cannot be empty")

        logger.info(f"Running single post pipeline for: {keyword}")

        try:
            # Generate content
            article = self.content_generator.generate_article(
                keyword=keyword, language=language
            )

            # Enrich content
            enriched_content = self.enricher.inject_affiliate_links(article.content)

            # Generate image
            image_result = self.image_generator.generate_image(keyword)

            # Translate if needed
            if language != "en":
                content = self.translator.translate(
                    enriched_content, target_lang=language, source_lang="en"
                )
            else:
                content = enriched_content

            # Prepare labels and images
            labels = ["travel", "hotels", keyword]
            if language != "en":
                labels.append(f"{language}-translation")

            images = None
            if image_result and image_result.local_path:
                images = [image_result.local_path]
            elif image_result and image_result.url:
                images = [image_result.url]

            # Publish
            result = self.publisher.publish_post(
                title=article.title,
                content=content,
                labels=labels,
                images=images,
                dry_run=dry_run,
            )

            return result

        except Exception as e:
            logger.error(f"Single post pipeline failed: {e}")
            return PublishResult(
                url=None,
                post_id=None,
                title=keyword,
                published_at=None,
                success=False,
                error_message=str(e),
            )
