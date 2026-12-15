"""PasteArk — copy anything, paste it clean. Original never leaves the device."""
from .engine import process, catalog
from .redact import Finding, find_regex, redact

__all__ = ["process", "catalog", "Finding", "find_regex", "redact"]
__version__ = "0.1.0"
