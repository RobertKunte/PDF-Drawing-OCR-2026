"""Write OCR results to JSON and CSV."""

import csv
import json
import logging
from pathlib import Path

from ..engines.base import OCRResult

logger = logging.getLogger(__name__)


def write_json(results: list[OCRResult], out_path: Path) -> None:
    """Serialize results to JSON."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    data = [
        {
            "engine_name": r.engine_name,
            "image_path": r.image_path,
            "raw_text": r.raw_text,
            "confidence": r.confidence,
            "processing_time": r.processing_time,
            "metadata": r.metadata,
        }
        for r in results
    ]
    with out_path.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    logger.info("JSON results written to %s", out_path)


def write_csv(results: list[OCRResult], out_path: Path) -> None:
    """Serialize results to CSV (one row per engine/image)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "engine_name",
        "image_path",
        "confidence",
        "processing_time",
        "word_count",
        "raw_text",
    ]
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for r in results:
            writer.writerow(
                {
                    "engine_name": r.engine_name,
                    "image_path": r.image_path,
                    "confidence": f"{r.confidence:.1f}" if r.confidence else "",
                    "processing_time": f"{r.processing_time:.3f}",
                    "word_count": r.metadata.get("word_count", ""),
                    "raw_text": r.raw_text.replace("\n", " "),
                }
            )
    logger.info("CSV results written to %s", out_path)
