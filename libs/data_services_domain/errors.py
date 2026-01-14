class IngestError(Exception):
    """Raised for ingestion pipeline errors."""


class CredibilityError(Exception):
    """Raised when credibility inference fails."""


class DeduplicationError(Exception):
    """Raised when deduplication fails."""
