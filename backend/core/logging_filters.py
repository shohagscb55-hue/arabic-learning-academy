"""Logging filters."""
import logging


class SkipExpected503(logging.Filter):
    """503 is what the API answers on purpose when an optional feature is not configured (speech-to-text,
    YouTube search, SMS, Google sign-in, subscriptions) or the monthly AI budget is used up. Those are visible in
    `ops_check`; they must not page anyone as server errors. Real failures are 500 / 502."""

    def filter(self, record):
        return getattr(record, "status_code", None) != 503
