"""Configuration management for travel blog automation."""

import os
import logging
from dataclasses import dataclass
from typing import Literal

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # dotenv is optional, continue without it
    pass


@dataclass(frozen=True)
class Config:
    """Application configuration loaded from environment variables.

    Raises:
        ValueError: If required environment variables are missing or invalid.
    """

    gemini_api_key: str
    blogger_client_id: str
    blogger_client_secret: str
    blogger_refresh_token: str
    blog_id: str
    booking_affiliate_id: str | None
    agoda_affiliate_id: str | None
    unsplash_access_key: str | None
    posts_per_run: int
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

    @classmethod
    def load(cls) -> "Config":
        """Load configuration from environment variables.

        Returns:
            Config: Validated configuration instance.

        Raises:
            ValueError: If required environment variables are missing or invalid.
        """
        gemini_api_key = os.getenv("GEMINI_API_KEY", "")
        if not gemini_api_key:
            raise ValueError("GEMINI_API_KEY environment variable is required")

        blogger_client_id = os.getenv("BLOGGER_CLIENT_ID", "")
        if not blogger_client_id:
            raise ValueError("BLOGGER_CLIENT_ID environment variable is required")

        blogger_client_secret = os.getenv("BLOGGER_CLIENT_SECRET", "")
        if not blogger_client_secret:
            raise ValueError("BLOGGER_CLIENT_SECRET environment variable is required")

        blogger_refresh_token = os.getenv("BLOGGER_REFRESH_TOKEN", "")
        if not blogger_refresh_token:
            raise ValueError("BLOGGER_REFRESH_TOKEN environment variable is required")

        blog_id = os.getenv("BLOG_ID", "")
        if not blog_id:
            raise ValueError("BLOG_ID environment variable is required")

        posts_per_run_str = os.getenv("POSTS_PER_RUN", "5")
        try:
            posts_per_run = int(posts_per_run_str)
            if posts_per_run < 1:
                raise ValueError
        except ValueError:
            raise ValueError("POSTS_PER_RUN must be a positive integer")

        log_level = os.getenv("LOG_LEVEL", "INFO").upper()
        valid_log_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if log_level not in valid_log_levels:
            raise ValueError(f"LOG_LEVEL must be one of {valid_log_levels}")

        return cls(
            gemini_api_key=gemini_api_key,
            blogger_client_id=blogger_client_id,
            blogger_client_secret=blogger_client_secret,
            blogger_refresh_token=blogger_refresh_token,
            blog_id=blog_id,
            booking_affiliate_id=os.getenv("BOOKING_AFFILIATE_ID"),
            agoda_affiliate_id=os.getenv("AGODA_AFFILIATE_ID"),
            unsplash_access_key=os.getenv("UNSPLASH_ACCESS_KEY"),
            posts_per_run=posts_per_run,
            log_level=log_level,
        )
