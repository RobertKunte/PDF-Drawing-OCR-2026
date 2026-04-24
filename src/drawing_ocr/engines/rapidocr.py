"""RapidOCR engine — PP-OCR models via ONNX Runtime (CPU, Windows-friendly).

Uses the same PaddleOCR detector/recognizer weights as `paddleocr.py`,
but runs them through onnxruntime instead of paddlepaddle. This sidesteps
the paddlepaddle 3.x PIR/oneDNN crash on Windows CPU.
"""

import logging
import time

from PIL import Image

from .base import OCREngine, OCRResult

logger = logging.getLogger(__name__)


class RapidOCREngine(OCREngine):
    def __init__(self, lang: str = "en", use_textline_orientation: bool = True) -> None:
        # RapidOCR picks the recognizer model by language. "en" = latin script,
        # which covers German. Other options: "ch", "japan", "korean", ...
        # textline orientation catches rotated/vertical text (dimension lines).
        self._lang = lang
        self._use_cls = use_textline_orientation
        self._ocr = None  # lazy init — first call to extract() loads ONNX models

    def name(self) -> str:
        return "rapidocr"

    def is_available(self) -> bool:
        try:
            import rapidocr_onnxruntime  # noqa: F401
            return True
        except ImportError:
            return False

    def _get_ocr(self):
        if self._ocr is None:
            from rapidocr_onnxruntime import RapidOCR
            self._ocr = RapidOCR()
        return self._ocr

    def extract(self, image: Image.Image, image_path: str = "") -> OCRResult:
        import numpy as np

        ocr = self._get_ocr()
        img_array = np.array(image)

        start = time.perf_counter()
        raw_result, _elapse = ocr(img_array, use_cls=self._use_cls)
        elapsed = time.perf_counter() - start

        # rapidocr_onnxruntime returns (list[[box, text, score]], elapse_info)
        # or (None, None) if nothing was detected.
        lines: list[str] = []
        confidences: list[float] = []
        boxes: list = []

        for entry in (raw_result or []):
            box, text, conf = entry
            lines.append(text)
            confidences.append(float(conf))
            boxes.append(box)

        raw_text = "\n".join(lines)
        confidence = (sum(confidences) / len(confidences) * 100) if confidences else None

        logger.debug(
            "RapidOCR finished in %.2fs, %d lines, confidence=%.1f%%",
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
                "use_textline_orientation": self._use_cls,
                "word_count": len(lines),
                "bounding_boxes": boxes,
            },
        )
