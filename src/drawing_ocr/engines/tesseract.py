"""Tesseract OCR engine (baseline)."""

import logging
import time
from typing import Any

from PIL import Image

from .base import OCREngine, OCRResult

logger = logging.getLogger(__name__)


class TesseractEngine(OCREngine):
    def __init__(self, lang: str = "deu+eng", psm: int = 3) -> None:
        # psm=3 is Tesseract's auto default; psm=11 (sparse text) and psm=12
        # (sparse + OSD) typically beat auto on technical drawings where text
        # is scattered rather than in paragraphs.
        self._lang = lang
        self._psm = psm

    def name(self) -> str:
        return "tesseract"

    def is_available(self) -> bool:
        try:
            import pytesseract

            pytesseract.get_tesseract_version()
            return True
        except Exception:
            return False

    def extract(self, image: Image.Image, image_path: str = "") -> OCRResult:
        import pytesseract

        config = f"--psm {self._psm}"

        start = time.perf_counter()
        data: dict[str, Any] = pytesseract.image_to_data(
            image,
            lang=self._lang,
            config=config,
            output_type=pytesseract.Output.DICT,
        )
        elapsed = time.perf_counter() - start

        # Build raw text preserving line breaks
        raw_text = pytesseract.image_to_string(image, lang=self._lang, config=config)

        # Compute mean confidence from words with conf > 0
        confidences = [
            c for c in data["conf"] if isinstance(c, (int, float)) and c > 0
        ]
        confidence = sum(confidences) / len(confidences) if confidences else None

        logger.debug(
            "Tesseract finished in %.2fs (psm=%d), confidence=%.1f%%",
            elapsed,
            self._psm,
            confidence or 0,
        )

        return OCRResult(
            engine_name=self.name(),
            image_path=image_path,
            raw_text=raw_text.strip(),
            confidence=confidence,
            processing_time=elapsed,
            metadata={"lang": self._lang, "psm": self._psm, "word_count": len(confidences)},
        )
