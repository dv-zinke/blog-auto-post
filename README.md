# Automated Travel Blog Pipeline

An intelligent automated blog posting system that generates SEO-optimized travel and hotel content using AI, with multi-language support, affiliate link injection, and automatic image sourcing.

## Features

- **AI Content Generation**: Uses Google Gemini 2.0 Flash API to generate engaging travel articles (1000-2000 words)
- **SEO Keyword Research**: Automatically discovers trending travel/hotel keywords using Google Trends data
- **Multi-Language Support**: Generate content in English, Korean, Japanese, Spanish, and Chinese
- **Affiliate Link Injection**: Automatically injects Booking.com and Agoda affiliate links into content
- **Image Sourcing**: Fetches relevant travel images from Unsplash API with fallback to curated placeholders
- **Blogger Integration**: Publishes directly to Google Blogger via OAuth2
- **Rate Limiting**: Respects API rate limits with built-in retry logic
- **Dry Run Mode**: Test the pipeline without publishing

## Project Structure

```
blog/
├── src/
│   ├── main.py              # CLI entry point
│   ├── config.py            # Configuration management
│   ├── pipeline/
│   │   └── runner.py        # Pipeline orchestration
│   ├── content/
│   │   ├── generator.py     # AI content generation
│   │   └── enricher.py      # Affiliate link injection
│   ├── translation/
│   │   └── translator.py    # Multi-language translation
│   ├── images/
│   │   └── generator.py     # Image sourcing
│   ├── seo/
│   │   └── keyword_researcher.py  # Keyword discovery
│   └── utils/
│       └── logging.py       # Logging configuration
├── tests/                   # Test suite
├── logs/                    # Application logs
├── static/images/           # Downloaded images
└── .env                     # Environment variables (create from .env.example)
```

## Setup Instructions

### 1. Prerequisites

- Python 3.11 or higher
- pip package manager

### 2. Install Dependencies

```bash
# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

Or using pip with pyproject.toml:

```bash
pip install -e ".[dev]"
```

### 3. Configure Environment Variables

Copy the example environment file and fill in your API credentials:

```bash
cp .env.example .env
```

Edit `.env` with your credentials:

```bash
# Required: Gemini API for content generation
GEMINI_API_KEY=your_gemini_api_key_here

# Required: Blogger API OAuth2 credentials
BLOGGER_CLIENT_ID=your_blogger_client_id_here
BLOGGER_CLIENT_SECRET=your_blogger_client_secret_here
BLOGGER_REFRESH_TOKEN=your_blogger_refresh_token_here
BLOG_ID=your_blog_id_here

# Optional: Affiliate tracking
BOOKING_AFFILIATE_ID=your_booking_affiliate_id
AGODA_AFFILIATE_ID=your_agoda_affiliate_id

# Optional: Image sourcing
UNSPLASH_ACCESS_KEY=your_unsplash_access_key

# Pipeline Settings
POSTS_PER_RUN=5

# Logging
LOG_LEVEL=INFO
```

### 4. Obtaining API Keys

#### Gemini API Key
1. Go to [Google AI Studio](https://aistudio.google.com/)
2. Create a new API key
3. Add it to `GEMINI_API_KEY`

#### Blogger OAuth2 Credentials
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select existing
3. Enable Blogger API v3
4. Go to APIs & Services > Credentials
5. Create OAuth 2.0 credentials (Desktop app)
6. Set up OAuth consent screen
7. Generate refresh token using OAuth flow or use a tool like [oauth2l](https://github.com/google/oauth2l)

#### Unsplash Access Key (Optional)
1. Sign up at [Unsplash Developers](https://unsplash.com/developers)
2. Create a new application
3. Copy the Access Key to `UNSPLASH_ACCESS_KEY`

#### Booking.com/Agoda Affiliate IDs (Optional)
- Sign up for their respective affiliate programs
- Add your affiliate IDs to track bookings

## CLI Usage

### Basic Commands

```bash
# Execute one pipeline run (publishes posts)
python -m src.main --run

# Dry run - show what would be posted (no actual publishing)
python -m src.main --dry-run

# Override number of posts to generate
python -m src.main --run --posts 3

# Generate specific languages
python -m src.main --run --languages en,ko,ja

# Combine options
python -m src.main --dry-run --posts 1 --languages en
```

### Command-Line Options

| Option | Description |
|--------|-------------|
| `--run` | Execute pipeline and publish posts to Blogger |
| `--dry-run` | Show what would be posted without actually publishing |
| `--posts N` | Override the number of posts to generate |
| `--langs LANGS` | Comma-separated list of language codes (en, ko, ja, es, zh) |
| `--log-level LEVEL` | Override logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL) |
| `--help` | Show help message |

### Exit Codes

- `0` = Success (all posts published successfully)
- `1` = Error (configuration issue or any posts failed)

## Scheduling with Cron

### Linux/macOS

Add to your crontab (`crontab -e`):

```cron
# Run daily at 9 AM
0 9 * * * cd /path/to/blog && /path/to/venv/bin/python -m src.main --run >> /path/to/blog/logs/cron.log 2>&1

# Run every 6 hours
0 */6 * * * cd /path/to/blog && /path/to/venv/bin/python -m src.main --run

# Run dry-run every hour for testing
0 * * * * cd /path/to/blog && /path/to/venv/bin/python -m src.main --dry-run
```

### Windows Task Scheduler

1. Open Task Scheduler
2. Create Basic Task
3. Set trigger (e.g., Daily at 9 AM)
4. Action: Start a program
   - Program: `C:\path\to\venv\Scripts\python.exe`
   - Arguments: `-m src.main --run`
   - Start in: `C:\path\to\blog`

## Configuration Options

| Environment Variable | Required | Default | Description |
|---------------------|----------|---------|-------------|
| `GEMINI_API_KEY` | Yes | - | Google Gemini API key for content generation |
| `BLOGGER_CLIENT_ID` | Yes | - | OAuth2 client ID for Blogger API |
| `BLOGGER_CLIENT_SECRET` | Yes | - | OAuth2 client secret for Blogger API |
| `BLOGGER_REFRESH_TOKEN` | Yes | - | OAuth2 refresh token for Blogger API |
| `BLOG_ID` | Yes | - | Blogger blog ID (found in Blogger URL) |
| `BOOKING_AFFILIATE_ID` | No | - | Booking.com affiliate tracking ID |
| `AGODA_AFFILIATE_ID` | No | - | Agoda affiliate tracking ID |
| `UNSPLASH_ACCESS_KEY` | No | - | Unsplash API key for images |
| `POSTS_PER_RUN` | No | 5 | Number of posts to generate per run |
| `LOG_LEVEL` | No | INFO | Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL) |

## Troubleshooting

### "Missing GEMINI_API_KEY environment variable"
- Ensure `.env` file exists in the project root
- Verify the variable is set correctly (no extra spaces)
- Run `source .env` or restart your terminal

### "Invalid language codes"
- Valid codes are: `en`, `ko`, `ja`, `es`, `zh`
- Use comma-separated format: `en,ko,ja`

### "Rate limit reached"
- The pipeline automatically respects API rate limits
- If you see this frequently, reduce `POSTS_PER_RUN`
- Check your API tier limits

### Blogger authentication fails
- Verify your OAuth2 credentials are correct
- Ensure the refresh token is valid (may need to regenerate)
- Check that Blogger API v3 is enabled in Google Cloud Console

### No images are downloaded
- Check `UNSPLASH_ACCESS_KEY` is valid
- Verify network connectivity
- The pipeline falls back to placeholder images automatically

### Posts not appearing on Blogger
- Check logs in `logs/blog.log` for errors
- Verify `BLOG_ID` matches your blog
- Ensure dry-run mode is off (use `--run` not `--dry-run`)

### View detailed logs
```bash
# Console shows INFO+ by default
# Log file contains DEBUG+ details
tail -f logs/blog.log
```

## Development

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src --cov-report=html

# Run specific test file
pytest tests/test_content_generator.py
```

### Code Structure

- **Config**: Loads and validates environment variables
- **PipelineRunner**: Orchestrates the entire workflow
- **ContentGenerator**: AI-powered article generation
- **Translator**: Multi-language content translation
- **ImageGenerator**: Image sourcing and downloading
- **KeywordResearcher**: SEO keyword discovery
- **AffiliateLinkInjector**: Affiliate link injection

## License

MIT License - see LICENSE file for details

## Contributing

Contributions welcome! Please read the contributing guidelines and submit pull requests to the main repository.
