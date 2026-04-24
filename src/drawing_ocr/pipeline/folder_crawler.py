"""Recursively find PDF files in a directory tree."""

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def find_pdfs(root: Path, glob: str = "**/*.pdf") -> list[Path]:
    """Return all PDF files under *root* matching *glob* (case-insensitive)."""
    pdfs = sorted(root.glob(glob))
    # Also catch upper-case extensions on case-sensitive file systems
    if not any(p.suffix.lower() == ".pdf" for p in pdfs):
        pdfs += sorted(root.glob("**/*.PDF"))

    pdfs = [p for p in pdfs if p.suffix.lower() == ".pdf"]
    logger.info("Found %d PDF(s) in %s", len(pdfs), root)
    return pdfs
