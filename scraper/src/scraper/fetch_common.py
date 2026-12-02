"""Settings and the error type shared by the brand fetch scripts.

`fetch_starbucks.py` still has its own copy; it moves here in a later change.
"""

USER_AGENT = (
    "cafe-drink-nutrition-scraper (+https://github.com/je25th/cafe-drink-nutrition)"
)
DELAY_SECONDS = 1.5
TIMEOUT_SECONDS = 10


class FetchError(Exception):
    """A page could not be downloaded or is not what the fetch expects."""
