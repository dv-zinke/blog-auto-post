#!/usr/bin/env python3
"""CLI entry point for automated travel blog pipeline.

Usage:
    python -m src.main --run         # Execute one pipeline run
    python -m src.main --dry-run     # Show what would be posted
    python -m src.main --posts 3     # Override posts_per_run
    python -m src.main --languages en,ko,ja  # Override languages
    python -m src.main --help        # Show usage
"""

import argparse
import logging
import sys
from pathlib import Path

from src.config import Config
from src.pipeline.runner import PipelineRunner
from src.utils.logging import setup_logging


def parse_arguments() -> argparse.Namespace:
    """Parse command line arguments.

    Returns:
        Parsed arguments namespace
    """
    parser = argparse.ArgumentParser(
        description="Automated travel blog content generation and publishing pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m src.main --run
  python -m src.main --dry-run --posts 3
  python -m src.main --run --languages en,ko
  python -m src.main --dry-run --posts 1 --languages en

Cron example (daily execution at 9 AM):
  0 9 * * * cd /path/to/blog && /path/to/venv/bin/python -m src.main --run
        """
    )

    # Mode selection
    mode_group = parser.add_mutually_exclusive_group(required=True)
    mode_group.add_argument(
        "--run",
        action="store_true",
        help="Execute the pipeline and publish posts"
    )
    mode_group.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be posted without actually publishing"
    )

    # Optional overrides
    parser.add_argument(
        "--posts",
        type=int,
        metavar="N",
        help="Override the number of posts to generate (default: from POSTS_PER_RUN env var)"
    )

    parser.add_argument(
        "--languages",
        type=str,
        metavar="LANGS",
        help="Comma-separated list of language codes (en, ko, ja, es, zh)"
    )

    parser.add_argument(
        "--log-level",
        type=str,
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help="Override logging level (default: from LOG_LEVEL env var)"
    )

    return parser.parse_args()


def validate_languages(languages_str: str | None) -> list[str] | None:
    """Validate and parse language codes.

    Args:
        languages_str: Comma-separated language codes

    Returns:
        List of validated language codes or None

    Raises:
        ValueError: If language codes are invalid
    """
    if not languages_str:
        return None

    valid_languages = {"en", "ko", "ja", "es", "zh"}
    languages = [lang.strip().lower() for lang in languages_str.split(",")]

    invalid = [lang for lang in languages if lang not in valid_languages]
    if invalid:
        raise ValueError(
            f"Invalid language codes: {', '.join(invalid)}. "
            f"Valid codes: {', '.join(sorted(valid_languages))}"
        )

    return languages


def handle_common_errors(error: Exception) -> int:
    """Provide helpful error messages for common issues.

    Args:
        error: The exception that occurred

    Returns:
        Exit code (always 1 for errors)
    """
    error_msg = str(error)

    if "GEMINI_API_KEY" in error_msg:
        logging.error("Missing GEMINI_API_KEY environment variable")
        logging.error("Please set GEMINI_API_KEY in your .env file")
    elif "BLOGGER_CLIENT_ID" in error_msg:
        logging.error("Missing BLOGGER_CLIENT_ID environment variable")
        logging.error("Please set BLOGGER_CLIENT_ID in your .env file")
    elif "BLOGGER_CLIENT_SECRET" in error_msg:
        logging.error("Missing BLOGGER_CLIENT_SECRET environment variable")
        logging.error("Please set BLOGGER_CLIENT_SECRET in your .env file")
    elif "BLOGGER_REFRESH_TOKEN" in error_msg:
        logging.error("Missing BLOGGER_REFRESH_TOKEN environment variable")
        logging.error("Please set BLOGGER_REFRESH_TOKEN in your .env file")
    elif "BLOG_ID" in error_msg:
        logging.error("Missing BLOG_ID environment variable")
        logging.error("Please set BLOG_ID in your .env file")
    elif "POSTS_PER_RUN" in error_msg:
        logging.error("Invalid POSTS_PER_RUN environment variable")
        logging.error("POSTS_PER_RUN must be a positive integer")
    elif "LOG_LEVEL" in error_msg:
        logging.error("Invalid LOG_LEVEL environment variable")
        logging.error("Valid levels: DEBUG, INFO, WARNING, ERROR, CRITICAL")
    elif "Invalid language codes" in error_msg:
        logging.error(str(error))
    else:
        logging.error(f"Unexpected error: {error_msg}", exc_info=True)

    return 1


def main() -> int:
    """Main entry point for the CLI.

    Returns:
        Exit code (0 = success, 1 = error)
    """
    # Parse command line arguments
    args = parse_arguments()

    try:
        # Load configuration
        config = Config.load()

        # Override log level if specified
        log_level = args.log_level or config.log_level
        setup_logging(log_level)

        # Validate languages if provided
        languages = None
        if args.languages:
            try:
                languages = validate_languages(args.languages)
            except ValueError as e:
                return handle_common_errors(e)

        # Determine run mode
        dry_run = args.dry_run

        if dry_run:
            logging.info("=" * 60)
            logging.info("DRY RUN MODE - No posts will be published")
            logging.info("=" * 60)
        else:
            logging.info("=" * 60)
            logging.info("PRODUCTION MODE - Posts will be published to Blogger")
            logging.info("=" * 60)

        # Initialize and run pipeline
        runner = PipelineRunner(config=config, dry_run=dry_run)

        result = runner.run(
            posts_per_run=args.posts,
            languages=languages
        )

        # Output summary
        logging.info("=" * 60)
        logging.info("PIPELINE SUMMARY")
        logging.info("=" * 60)
        logging.info(f"Posts generated: {result.posts_generated}")
        logging.info(f"Posts published: {result.posts_published}")

        if result.errors:
            logging.error(f"Errors encountered: {len(result.errors)}")
            for error in result.errors:
                logging.error(f"  - {error}")

        logging.info("=" * 60)

        # Return appropriate exit code
        if result.success:
            logging.info("Pipeline completed successfully")
            return 0
        else:
            logging.error("Pipeline completed with errors")
            return 1

    except ValueError as e:
        # Configuration or validation errors
        return handle_common_errors(e)

    except Exception as e:
        # Unexpected errors
        logging.error(f"Unexpected error: {str(e)}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
