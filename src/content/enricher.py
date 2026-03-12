"""Content enrichment module for injecting affiliate links.

This module provides functionality to automatically inject affiliate links
for hotel booking platforms (Booking.com, Agoda) into blog content.
"""

import logging
import re
from typing import Optional
from urllib.parse import quote_plus

logger = logging.getLogger(__name__)

# Hotel name patterns for extraction
HOTEL_PATTERNS = [
    r'\b([A-Z][a-z]*\s+(?:Hotel|Resort|Inn|Suites|Lodge))\b',
    r'\b([A-Z][a-z]*\s+[A-Z][a-z]*\s+(?:Hotel|Resort|Inn|Suites|Lodge))\b',
    r'\b([A-Z][a-z]*\s+(?:Boutique|Palace|Grand|Spa|Villa)\s+(?:Hotel|Resort|Inn|Suites|Lodge))\b',
    r'\b(The\s+[A-Z][a-z]+\s+(?:Hotel|Resort|Inn|Suites|Lodge))\b',
]


class AffiliateLinkInjector:
    """Inject affiliate links for hotel booking platforms into content.

    This class generates properly formatted affiliate links for Booking.com
    and Agoda, and injects them into HTML content while preserving structure.
    """

    def __init__(
        self,
        booking_affiliate_id: Optional[str] = None,
        agoda_affiliate_id: Optional[str] = None
    ):
        """Initialize the affiliate link injector.

        Args:
            booking_affiliate_id: Booking.com affiliate ID (aid parameter)
            agoda_affiliate_id: Agoda affiliate ID (cid parameter)
        """
        self.booking_affiliate_id = booking_affiliate_id
        self.agoda_affiliate_id = agoda_affiliate_id

        if not booking_affiliate_id and not agoda_affiliate_id:
            logger.warning("No affiliate IDs provided - links will be generated without tracking")

        logger.info(
            f"AffiliateLinkInjector initialized (Booking.com: {bool(booking_affiliate_id)}, "
            f"Agoda: {bool(agoda_affiliate_id)})"
        )

    def generate_booking_link(self, hotel_name: str) -> str:
        """Generate a Booking.com affiliate link.

        Args:
            hotel_name: Name of the hotel to search for

        Returns:
            Full Booking.com affiliate URL with tracking parameters
        """
        base_url = "https://www.booking.com/searchresults.html"
        params = []

        if self.booking_affiliate_id:
            params.append(f"aid={self.booking_affiliate_id}")

        # URL-encode the hotel name for the search query
        search_query = quote_plus(hotel_name)
        params.append(f"ss={search_query}")

        # Add label parameter for tracking
        params.append("label=affiliate-link")

        url = f"{base_url}?{'&'.join(params)}"
        logger.debug(f"Generated Booking.com link for: {hotel_name}")
        return url

    def generate_agoda_link(self, hotel_name: str) -> str:
        """Generate an Agoda affiliate link.

        Args:
            hotel_name: Name of the hotel to search for

        Returns:
            Full Agoda affiliate URL with tracking parameters
        """
        base_url = "https://www.agoda.com/search"
        params = []

        if self.agoda_affiliate_id:
            params.append(f"cid={self.agoda_affiliate_id}")

        # URL-encode the hotel name for the search query
        search_query = quote_plus(hotel_name)
        params.append(f"keyword={search_query}")

        # Add click tracking parameter
        params.append("label=affiliate-link")

        url = f"{base_url}?{'&'.join(params)}"
        logger.debug(f"Generated Agoda link for: {hotel_name}")
        return url

    def create_affiliate_html(
        self,
        hotel_name: str,
        include_agoda: bool = True
    ) -> str:
        """Create HTML for affiliate links to a hotel.

        Args:
            hotel_name: Name of the hotel
            include_agoda: Whether to include Agoda link in addition to Booking.com

        Returns:
            HTML string with properly formatted affiliate links
        """
        booking_link = self.generate_booking_link(hotel_name)
        booking_html = (
            f'<a href="{booking_link}" target="_blank" rel="nofollow sponsored">'
            f'{hotel_name}</a>'
        )

        if include_agoda and self.agoda_affiliate_id:
            agoda_link = self.generate_agoda_link(hotel_name)
            agoda_html = (
                f' <a href="{agoda_link}" target="_blank" rel="nofollow sponsored">'
                f'(View on Agoda)</a>'
            )
            return booking_html + agoda_html

        return booking_html

    def extract_hotel_names(self, content: str) -> list[str]:
        """Extract hotel names from HTML content.

        Args:
            content: HTML content to search for hotel names

        Returns:
            List of unique hotel names found in the content
        """
        hotel_names = set()

        # Remove HTML tags to focus on text content
        text_content = re.sub(r'<[^>]+>', ' ', content)
        text_content = re.sub(r'\s+', ' ', text_content).strip()

        # Try each pattern to find hotel names
        for pattern in HOTEL_PATTERNS:
            matches = re.finditer(pattern, text_content)
            for match in matches:
                # Get the matched hotel name
                hotel_name = match.group(0).strip()
                if hotel_name and len(hotel_name) > 3:  # Minimum reasonable length
                    hotel_names.add(hotel_name)

        result = sorted(list(hotel_names))
        logger.debug(f"Extracted {len(result)} hotel names from content")
        return result

    def inject_affiliate_links(
        self,
        content: str,
        hotels: list[str] | None = None,
        include_agoda: bool = True
    ) -> str:
        """Inject affiliate links for specified hotels into HTML content.

        This method preserves the original HTML structure and only replaces
        plain text hotel names with affiliate-linked versions.

        Args:
            content: HTML content to enrich with affiliate links
            hotels: List of hotel names to link (if None, extracts from content)
            include_agoda: Whether to include Agoda links

        Returns:
            HTML content with affiliate links injected
        """
        if not content:
            logger.warning("Empty content provided for affiliate link injection")
            return content

        # Extract hotel names if not provided
        if hotels is None:
            hotels = self.extract_hotel_names(content)

        if not hotels:
            logger.info("No hotel names found for affiliate link injection")
            return content

        logger.info(f"Injecting affiliate links for {len(hotels)} hotels")

        enriched_content = content

        # Inject links for each hotel
        for hotel in hotels:
            # Escape special regex characters in hotel name
            escaped_name = re.escape(hotel)

            # Simple pattern: find hotel name not already inside <a> tag
            # We'll use a simpler approach: replace the first occurrence
            # that's not already within an <a> tag
            pattern = rf'({escaped_name})'

            # Replace with affiliate link HTML
            affiliate_html = self.create_affiliate_html(hotel, include_agoda)

            # Replace only the first occurrence per hotel to avoid over-linking
            # Use a simple approach - find and replace
            # We'll split by <a> tags to avoid replacing within existing links
            parts = enriched_content.split('<a')
            new_parts = []

            for i, part in enumerate(parts):
                if i == 0:
                    # First part - can replace here
                    new_part = re.sub(
                        pattern,
                        affiliate_html,
                        part,
                        count=1,
                        flags=re.IGNORECASE
                    )
                    new_parts.append(new_part)
                else:
                    # Subsequent parts are inside or after <a> tags
                    # Don't replace within links
                    # If this part contains </a>, we can replace after that
                    if '</a>' in part:
                        link_end = part.find('</a>') + 4
                        before_link = part[:link_end]
                        after_link = part[link_end:]
                        after_link = re.sub(
                            pattern,
                            affiliate_html,
                            after_link,
                            count=1,
                            flags=re.IGNORECASE
                        )
                        new_parts.append(before_link + after_link)
                    else:
                        new_parts.append(part)

            enriched_content = '<a'.join(new_parts)

        logger.info("Affiliate link injection completed")
        return enriched_content

    def inject_affiliate_links_in_section(
        self,
        content: str,
        section_heading: str = "Where to Stay",
        include_agoda: bool = True
    ) -> str:
        """Inject affiliate links specifically in a "Where to Stay" section.

        This is a convenience method that targets the section where hotel
        recommendations are typically made.

        Args:
            content: HTML content to enrich
            section_heading: Heading text to target (default: "Where to Stay")
            include_agoda: Whether to include Agoda links

        Returns:
            HTML content with affiliate links in the target section
        """
        # Find the section with the heading
        # Pattern: match from h2 tag to next h2 or end of content
        pattern = rf'<h2[^>]*>{re.escape(section_heading)}[^<]*</h2>(.*?)(?=<h2|$)'
        match = re.search(pattern, content, re.DOTALL | re.IGNORECASE)

        if not match:
            logger.warning(f"Section '{section_heading}' not found in content")
            return content

        section_content = match.group(0)  # Full match including h2
        section_body = match.group(1)  # Just the content after h2

        # Extract hotel names from this section only
        hotels = self.extract_hotel_names(section_content)

        if not hotels:
            logger.info(f"No hotel names found in '{section_heading}' section")
            return content

        # Inject links in the full section
        enriched_section = self.inject_affiliate_links(
            section_content,
            hotels,
            include_agoda
        )

        # Replace the section in the original content
        enriched_content = content.replace(section_content, enriched_section)

        return enriched_content
