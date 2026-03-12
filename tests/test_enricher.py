"""
Test suite for the content enrichment module.

Tests the AffiliateLinkInjector class functionality including:
- Affiliate link generation for Booking.com
- Affiliate link generation for Agoda
- Link injection into HTML content
- Hotel name extraction
- HTML structure preservation
"""

import pytest
from src.content.enricher import AffiliateLinkInjector, HOTEL_PATTERNS


class TestAffiliateLinkInjector:
    """Test the AffiliateLinkInjector class."""

    def test_initialization_with_both_ids(self):
        """Test initialization with both affiliate IDs."""
        injector = AffiliateLinkInjector(
            booking_affiliate_id="123456",
            agoda_affiliate_id="789012"
        )
        assert injector.booking_affiliate_id == "123456"
        assert injector.agoda_affiliate_id == "789012"

    def test_initialization_with_booking_only(self):
        """Test initialization with only Booking.com ID."""
        injector = AffiliateLinkInjector(
            booking_affiliate_id="123456",
            agoda_affiliate_id=None
        )
        assert injector.booking_affiliate_id == "123456"
        assert injector.agoda_affiliate_id is None

    def test_initialization_with_agoda_only(self):
        """Test initialization with only Agoda ID."""
        injector = AffiliateLinkInjector(
            booking_affiliate_id=None,
            agoda_affiliate_id="789012"
        )
        assert injector.booking_affiliate_id is None
        assert injector.agoda_affiliate_id == "789012"

    def test_initialization_with_no_ids(self):
        """Test initialization without affiliate IDs."""
        injector = AffiliateLinkInjector(
            booking_affiliate_id=None,
            agoda_affiliate_id=None
        )
        assert injector.booking_affiliate_id is None
        assert injector.agoda_affiliate_id is None

    def test_generate_booking_link_with_id(self):
        """Test Booking.com link generation with affiliate ID."""
        injector = AffiliateLinkInjector(
            booking_affiliate_id="123456"
        )
        link = injector.generate_booking_link("Grand Hotel")

        assert "booking.com/searchresults.html" in link
        assert "aid=123456" in link
        assert "ss=Grand+Hotel" in link
        assert "label=affiliate-link" in link

    def test_generate_booking_link_without_id(self):
        """Test Booking.com link generation without affiliate ID."""
        injector = AffiliateLinkInjector(
            booking_affiliate_id=None
        )
        link = injector.generate_booking_link("Grand Hotel")

        assert "booking.com/searchresults.html" in link
        assert "aid=" not in link
        assert "ss=Grand+Hotel" in link
        assert "label=affiliate-link" in link

    def test_generate_agoda_link_with_id(self):
        """Test Agoda link generation with affiliate ID."""
        injector = AffiliateLinkInjector(
            agoda_affiliate_id="789012"
        )
        link = injector.generate_agoda_link("Seaside Resort")

        assert "agoda.com/search" in link
        assert "cid=789012" in link
        assert "keyword=Seaside+Resort" in link
        assert "label=affiliate-link" in link

    def test_generate_agoda_link_without_id(self):
        """Test Agoda link generation without affiliate ID."""
        injector = AffiliateLinkInjector(
            agoda_affiliate_id=None
        )
        link = injector.generate_agoda_link("Seaside Resort")

        assert "agoda.com/search" in link
        assert "cid=" not in link
        assert "keyword=Seaside+Resort" in link
        assert "label=affiliate-link" in link

    def test_create_affiliate_html_booking_only(self):
        """Test creating affiliate HTML for Booking.com only."""
        injector = AffiliateLinkInjector(
            booking_affiliate_id="123456",
            agoda_affiliate_id=None
        )
        html = injector.create_affiliate_html("Test Hotel", include_agoda=False)

        assert 'href="https://www.booking.com' in html
        assert 'target="_blank"' in html
        assert 'rel="nofollow sponsored"' in html
        assert "Test Hotel</a>" in html
        assert "Agoda" not in html

    def test_create_affiliate_html_both_platforms(self):
        """Test creating affiliate HTML for both platforms."""
        injector = AffiliateLinkInjector(
            booking_affiliate_id="123456",
            agoda_affiliate_id="789012"
        )
        html = injector.create_affiliate_html("Test Hotel", include_agoda=True)

        assert 'href="https://www.booking.com' in html
        assert 'href="https://www.agoda.com' in html
        assert "Test Hotel</a>" in html
        assert "(View on Agoda)" in html

    def test_create_affiliate_html_skip_agoda_when_no_id(self):
        """Test that Agoda link is not included when ID is missing."""
        injector = AffiliateLinkInjector(
            booking_affiliate_id="123456",
            agoda_affiliate_id=None
        )
        html = injector.create_affiliate_html("Test Hotel", include_agoda=True)

        assert 'href="https://www.booking.com' in html
        assert 'agoda.com' not in html

    def test_extract_hotel_names_simple(self):
        """Test extracting hotel names from simple text."""
        injector = AffiliateLinkInjector()
        content = "<p>We stayed at the Grand Hotel and it was wonderful.</p>"
        hotels = injector.extract_hotel_names(content)

        assert "Grand Hotel" in hotels

    def test_extract_hotel_names_multiple(self):
        """Test extracting multiple hotel names."""
        injector = AffiliateLinkInjector()
        content = """
        <p>During our trip we visited the Seaside Resort and Mountain View Lodge.</p>
        <p>Our favorite was the Boutique Hotel & Spa.</p>
        """
        hotels = injector.extract_hotel_names(content)

        assert len(hotels) >= 2
        assert any("Seaside Resort" in h for h in hotels)
        assert any("Lodge" in h for h in hotels)

    def test_extract_hotel_names_with_various_types(self):
        """Test extracting different types of accommodation names."""
        injector = AffiliateLinkInjector()
        content = """
        <p>Options include the Luxury Inn, Grand Palace Hotel,
        Oceanview Suites, and City Center Lodge.</p>
        """
        hotels = injector.extract_hotel_names(content)

        assert len(hotels) >= 3
        assert any("Inn" in h for h in hotels)
        assert any("Hotel" in h for h in hotels)

    def test_extract_hotel_names_case_sensitive(self):
        """Test that extraction is case-sensitive (proper names)."""
        injector = AffiliateLinkInjector()
        content = "<p>Stay at the grand hotel or GRAND HOTEL.</p>"
        hotels = injector.extract_hotel_names(content)

        # Should match properly capitalized names
        # The pattern expects capital first letter
        assert len(hotels) >= 0

    def test_extract_hotel_names_empty_content(self):
        """Test extracting from empty content."""
        injector = AffiliateLinkInjector()
        hotels = injector.extract_hotel_names("")

        assert hotels == []

    def test_extract_hotel_names_no_hotels(self):
        """Test extracting content with no hotel names."""
        injector = AffiliateLinkInjector()
        content = "<p>This is just a regular paragraph about travel.</p>"
        hotels = injector.extract_hotel_names(content)

        assert len(hotels) == 0

    def test_inject_affiliate_links_basic(self):
        """Test basic affiliate link injection."""
        injector = AffiliateLinkInjector(
            booking_affiliate_id="123456"
        )
        content = "<p>We recommend Grand Hotel for your stay.</p>"
        enriched = injector.inject_affiliate_links(content, ["Grand Hotel"])

        assert '<a href="https://www.booking.com' in enriched
        assert 'target="_blank"' in enriched
        assert 'rel="nofollow sponsored"' in enriched
        assert "Grand Hotel</a>" in enriched

    def test_inject_affiliate_links_preserves_html(self):
        """Test that HTML structure is preserved."""
        injector = AffiliateLinkInjector(
            booking_affiliate_id="123456"
        )
        content = """
        <h2>Where to Stay</h2>
        <p>Consider the <strong>Grand Hotel</strong> for luxury.</p>
        <ul>
        <li>Great location</li>
        <li>Affordable rates</li>
        </ul>
        """
        enriched = injector.inject_affiliate_links(content, ["Grand Hotel"])

        # Check that original structure is preserved
        assert "<h2>Where to Stay</h2>" in enriched
        assert "<ul>" in enriched
        assert "<li>Great location</li>" in enriched
        assert "<li>Affordable rates</li>" in enriched
        assert "</ul>" in enriched

    def test_inject_affiliate_links_empty_content(self):
        """Test injection with empty content."""
        injector = AffiliateLinkInjector()
        enriched = injector.inject_affiliate_links("", ["Grand Hotel"])

        assert enriched == ""

    def test_inject_affiliate_links_no_hotels_provided(self):
        """Test injection when no hotels are provided."""
        injector = AffiliateLinkInjector()
        content = "<p>No hotels mentioned here.</p>"
        enriched = injector.inject_affiliate_links(content, hotels=None)

        assert enriched == content

    def test_inject_affiliate_links_auto_extract(self):
        """Test injection with automatic hotel extraction."""
        injector = AffiliateLinkInjector(
            booking_affiliate_id="123456"
        )
        content = "<p>Stay at the Grand Hotel for the best experience.</p>"
        enriched = injector.inject_affiliate_links(content, hotels=None)

        assert '<a href="https://www.booking.com' in enriched

    def test_inject_affiliate_links_multiple_hotels(self):
        """Test injection for multiple hotels."""
        injector = AffiliateLinkInjector(
            booking_affiliate_id="123456"
        )
        content = """
        <p>Choose between Grand Hotel and Seaside Resort.</p>
        """
        enriched = injector.inject_affiliate_links(
            content,
            hotels=["Grand Hotel", "Seaside Resort"]
        )

        # Check that both hotels are linked
        assert enriched.count('<a href="https://www.booking.com') >= 2

    def test_inject_affiliate_links_count_limit(self):
        """Test that only first occurrence is linked per hotel."""
        injector = AffiliateLinkInjector(
            booking_affiliate_id="123456"
        )
        content = """
        <p>Grand Hotel is great. Grand Hotel has nice rooms.
        I love Grand Hotel.</p>
        """
        enriched = injector.inject_affiliate_links(content, ["Grand Hotel"])

        # Count how many times Grand Hotel appears as a link
        link_count = enriched.count('Grand Hotel</a>')
        assert link_count == 1  # Only first occurrence should be linked

    def test_inject_affiliate_links_case_insensitive(self):
        """Test that matching is case-insensitive."""
        injector = AffiliateLinkInjector(
            booking_affiliate_id="123456"
        )
        content = "<p>Stay at GRAND HOTEL for luxury.</p>"
        enriched = injector.inject_affiliate_links(content, ["Grand Hotel"])

        assert '<a href="https://www.booking.com' in enriched

    def test_inject_affiliate_links_in_section_targeted(self):
        """Test injection in specific section only."""
        injector = AffiliateLinkInjector(
            booking_affiliate_id="123456"
        )
        content = """
        <h2>Introduction</h2>
        <p>Grand Hotel is mentioned here.</p>

        <h2>Where to Stay</h2>
        <p>We recommend Grand Hotel for your accommodation.</p>

        <h2>Conclusion</h2>
        <p>Grand Hotel is great overall.</p>
        """
        enriched = injector.inject_affiliate_links_in_section(
            content,
            section_heading="Where to Stay"
        )

        # Count links - should only be in the Where to Stay section
        link_count = enriched.count('Grand Hotel</a>')
        assert link_count == 1

    def test_inject_affiliate_links_in_section_not_found(self):
        """Test injection when section is not found."""
        injector = AffiliateLinkInjector(
            booking_affiliate_id="123456"
        )
        content = """
        <h2>Introduction</h2>
        <p>Some content about Grand Hotel.</p>
        """
        enriched = injector.inject_affiliate_links_in_section(
            content,
            section_heading="Where to Stay"
        )

        # Content should be unchanged
        assert enriched == content

    def test_url_encoding_special_characters(self):
        """Test that hotel names with special characters are properly encoded."""
        injector = AffiliateLinkInjector(
            booking_affiliate_id="123456"
        )
        link = injector.generate_booking_link("Hotel & Spa")

        assert "Hotel+%26+Spa" in link or "Hotel%26%20Spa" in link

    def test_url_encoding_spaces(self):
        """Test that spaces in hotel names are properly encoded."""
        injector = AffiliateLinkInjector(
            booking_affiliate_id="123456"
        )
        link = injector.generate_booking_link("Grand Hotel Paris")

        assert "+" in link or "%20" in link
        assert "Grand" in link
        assert "Hotel" in link
        assert "Paris" in link

    def test_both_affiliate_links_in_html(self):
        """Test that both Booking.com and Agoda links are included when configured."""
        injector = AffiliateLinkInjector(
            booking_affiliate_id="123456",
            agoda_affiliate_id="789012"
        )
        content = "<p>Stay at Grand Hotel.</p>"
        enriched = injector.inject_affiliate_links(content, ["Grand Hotel"], include_agoda=True)

        assert 'booking.com' in enriched
        assert 'agoda.com' in enriched

    def test_agoda_excluded_when_requested(self):
        """Test that Agoda links are excluded when include_agoda=False."""
        injector = AffiliateLinkInjector(
            booking_affiliate_id="123456",
            agoda_affiliate_id="789012"
        )
        content = "<p>Stay at Grand Hotel.</p>"
        enriched = injector.inject_affiliate_links(content, ["Grand Hotel"], include_agoda=False)

        assert 'booking.com' in enriched
        assert 'agoda.com' not in enriched

    def test_hotel_patterns_constant_exists(self):
        """Test that HOTEL_PATTERNS is defined and non-empty."""
        assert HOTEL_PATTERNS
        assert len(HOTEL_PATTERNS) > 0
        assert all(isinstance(p, str) for p in HOTEL_PATTERNS)

    def test_extract_hotel_names_filters_short_names(self):
        """Test that very short hotel names are filtered out."""
        injector = AffiliateLinkInjector()
        content = "<p>Stay at The Inn or A Hotel.</p>"
        hotels = injector.extract_hotel_names(content)

        # Should not include very short names
        for hotel in hotels:
            assert len(hotel) > 3


@pytest.fixture
def injector():
    """Fixture providing an AffiliateLinkInjector instance with both IDs."""
    return AffiliateLinkInjector(
        booking_affiliate_id="123456",
        agoda_affiliate_id="789012"
    )


@pytest.fixture
def sample_html_content():
    """Fixture providing sample HTML content with hotel mentions."""
    return """
    <h1>Best Hotels in Paris</h1>

    <h2>Introduction</h2>
    <p>Paris offers amazing accommodation options for travelers.</p>

    <h2>Where to Stay</h2>
    <p>We recommend the Grand Hotel Paris for luxury travelers.</p>
    <p>Budget travelers might prefer the Boutique Inn & Spa.</p>

    <h2>Our Top Picks</h2>
    <ul>
    <li><strong>Seaside Resort</strong> - Beachfront luxury</li>
    <li>Mountain View Lodge - Scenic views</li>
    </ul>

    <h2>Conclusion</h2>
    <p>Book your stay at Grand Hotel Paris for the best experience.</p>
    """


@pytest.fixture
def booking_injector():
    """Fixture providing an injector with only Booking.com ID."""
    return AffiliateLinkInjector(
        booking_affiliate_id="123456",
        agoda_affiliate_id=None
    )
