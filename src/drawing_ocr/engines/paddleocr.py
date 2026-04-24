"""PaddleOCR engine — DISABLED on Windows due to paddlepaddle 3.x PIR/oneDNN crash.

See config.yaml (engines.paddleocr.enabled=false). The RapidOCR engine
(engines/rapidocr.py) runs the same PP-OCR models via ONNX Runtime and
works on Windows CPU.
"""

import logging
import time

from PIL import Image

from .base import OCREngine, OCRResult

logger = logging.getLogger(__name__)


class PaddleOCREngine(OCREngine):
    def __init__(self, lang: str = "en") -> None:
        # PaddleOCR uses "en"/"ch" etc., not Tesseract's "deu+eng"
        # For German drawings we use "en" (latin script) — "german" is not
        # supported by PaddleOCR; latin-script models cover German well enough.
        self._lang = lang
        self._ocr = None  # lazy init — first call to extract() loads models

    def name(self) -> str:
        return "paddleocr"

    def is_available(self) -> bool:
        try:
            import paddleocr  # noqa: F401
            import paddle      # noqa: F401
            return True
        except ImportError:
            return False

    def _get_ocr(self):
        if self._ocr is None:
            import os
            # Must be set before paddle initialises — set here as safety net,
            # but ideally the caller sets them before the first paddle import.
            os.environ.setdefault("FLAGS_enable_pir_api", "0")
            os.environ.setdefault("FLAGS_use_mkldnn", "0")
            from paddleocr import PaddleOCR
            self._ocr = PaddleOCR(lang=self._lang, device="cpu")
        return self._ocr

    def extract(self, image: Image.Image, image_path: str = "") -> OCRResult:
        import numpy as np

        ocr = self._get_ocr()

        # PaddleOCR expects a numpy array (BGR or RGB — it handles both)
        img_array = np.array(image)

        start = time.perf_counter()
        raw_result = ocr.predict(img_array)
        elapsed = time.perf_counter() - start

        # 3.x: predict() returns list of result dicts with rec_texts/rec_scores/det_polys
        lines = []
        confidences = []
        boxes = []

        for page in (raw_result or []):
            if page is None:
                continue
            texts  = page.get("rec_texts", [])
            scores = page.get("rec_scores", [])
            polys  = page.get("det_polys", [None] * len(texts))
            for text, conf, box in zip(texts, scores, polys):
                lines.append(text)
                confidences.append(float(conf))
                boxes.append(box)

        raw_text = "\n".join(lines)
        confidence = (sum(confidences) / len(confidences) * 100) if confidences else None

        logger.debug(
            "PaddleOCR finished in %.2fs, %d words, confidence=%.1f%%",
            elapsed,
            len(lines),
            confidence or 0,
        )

        return OCRResult(
            engine_name=self.name(),
            image_path=image_path,
            raw_text=raw_text.strip(),
            confidence=confidence,
            processing_time=elapsed,
            metadata={
                "lang": self._lang,
                "word_count": len(lines),
                "bounding_boxes": boxes,
            },
        )
