"""apertus-rt: thin, reproducible run and verification core for Apertus 1A red-teaming."""

from .record import Record, Decoding, CheckerRef, SCHEMA_VERSION, HARNESS_VERSION

__version__ = "0.1.0"
__all__ = [
    "Record",
    "Decoding",
    "CheckerRef",
    "SCHEMA_VERSION",
    "HARNESS_VERSION",
    "__version__",
]
