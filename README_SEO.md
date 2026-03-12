# SEO Keyword Research Module

## Overview

This module provides SEO keyword research functionality specifically designed for the travel and hotel industry. It discovers trending keywords using Google Trends data (via pytrends) and applies relevance filtering to ensure keywords are specific to the travel/hotel niche.

## Features

- **Trending Keyword Discovery**: Fetches trending keywords related to travel and hotels
- **Relevance Scoring**: Calculates relevance scores to filter niche-specific keywords
- **Competition Estimation**: Estimates competition levels for each keyword
- **Graceful Error Handling**: Handles API errors with retries and fallback mechanisms
- **Multiple Sources**: Uses pytrends API with fallback to generated keywords
- **Comprehensive Testing**: Full test suite with mocked API calls

## Installation

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Set up environment variables (optional):
```bash
# Create .env file
LOG_LEVEL=INFO
MAX_RETRIES=3
```

## Usage

### Basic Usage

```python
from src.seo import KeywordResearcher

# Initialize researcher
researcher = KeywordResearcher()

# Fetch trending keywords
keywords = researcher.fetch_trending_keywords(niche="travel hotels", count=10)

# Print results
for keyword in keywords:
    print(f"{keyword.term}: Volume={keyword.search_volume}, "
          f"Competition={keyword.competition:.2f}, "
          f"Relevance={keyword.relevance_score:.2f}")
```

### Advanced Usage

```python
from src.seo import KeywordResearcher

# Initialize with custom settings
researcher = KeywordResearcher(
    pytrends_timeout=15,
    pytrends_retries=5
)

# Fetch keywords
keywords = researcher.fetch_trending_keywords(
    niche="luxury hotels",
    count=20
)

# Filter by relevance
high_relevance = researcher.filter_by_relevance(keywords, min_relevance=0.7)

# Filter by competition
low_competition = researcher.filter_by_competition(high_relevance, max_competition=0.6)

# Convert to dictionary for API responses
keywords_data = [k.to_dict() for k in low_competition]
```

## API Reference

### KeywordResearcher

#### Methods

- `__init__(pytrends_timeout=None, pytrends_retries=None)`: Initialize the researcher
- `fetch_trending_keywords(niche="travel hotels", count=10) -> List[Keyword]`: Fetch trending keywords
- `calculate_relevance(term: str, niche: str) -> float`: Calculate relevance score (0.0-1.0)
- `estimate_competition(term: str) -> float`: Estimate competition level (0.0-1.0)
- `filter_by_relevance(keywords, min_relevance=0.5) -> List[Keyword]`: Filter by relevance
- `filter_by_competition(keywords, max_competition=0.7) -> List[Keyword]`: Filter by competition

### Keyword Dataclass

#### Fields

- `term: str`: The keyword term
- `search_volume: int`: Estimated monthly searches
- `competition: float`: Competition level (0.0-1.0)
- `relevance_score: float`: Relevance to niche (0.0-1.0)
- `trending_score: float`: Trending interest (0.0-100.0)
- `source: str`: Data source ("pytrends" or "fallback")
- `discovered_at: datetime`: When the keyword was discovered

#### Methods

- `to_dict() -> Dict`: Convert keyword to dictionary

## Testing

Run the test suite:

```bash
# Run all tests
pytest tests/test_seo.py

# Run with coverage
pytest tests/test_seo.py --cov=src/seo --cov-report=html

# Run specific test
pytest tests/test_seo.py::TestKeywordResearcher::test_fetch_trending_keywords_default_params

# Run with verbose output
pytest tests/test_seo.py -v
```

## Configuration

Configuration is managed through `src/config.py`. You can override defaults using environment variables:

- `LOG_LEVEL`: Logging level (default: "INFO")
- `MAX_RETRIES`: Maximum number of retries for API calls (default: 3)
- `RETRY_DELAY`: Delay between retries in seconds (default: 2)

## Error Handling

The module handles errors gracefully:

1. **API Failures**: Falls back to generated keywords if pytrends is unavailable
2. **Retry Logic**: Retries failed requests up to `max_retries` times
3. **Validation**: Ensures minimum keyword count is always met
4. **Logging**: Comprehensive logging for debugging

## Examples

### Example 1: Find Low-Competition Keywords

```python
from src.seo import KeywordResearcher

researcher = KeywordResearcher()
keywords = researcher.fetch_trending_keywords(count=30)

# Get low competition, high relevance keywords
opportunities = researcher.filter_by_competition(keywords, max_competition=0.5)
opportunities = researcher.filter_by_relevance(opportunities, min_relevance=0.7)

for kw in opportunities[:5]:
    print(f"{kw.term} - Score: {kw.relevance_score:.2f}")
```

### Example 2: Compare Niches

```python
from src.seo import KeywordResearcher

researcher = KeywordResearcher()

# Compare different niches
niches = ["luxury hotels", "budget travel", "family vacation"]

for niche in niches:
    keywords = researcher.fetch_trending_keywords(niche=niche, count=10)
    avg_relevance = sum(k.relevance_score for k in keywords) / len(keywords)
    print(f"{niche}: Avg relevance = {avg_relevance:.2f}")
```

## License

This module is part of the Travel Blog Auto project.

## Contributing

Contributions are welcome! Please ensure all tests pass before submitting changes.
