"""Abstract base class for all OCR engines."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image


@dataclass
class OCRResult:
    engine_name: str
    image_path: str
    raw_text: str
    confidence: float | None
    processing_time: float
    metadata: dict = field(default_factory=dict)


class OCREngine(ABC):
    @abstractmethod
    def name(self) -> str:
        """Unique engine identifier."""

    @abstractmethod
    def is_available(self) -> bool:
        """Check whether the engine is installed and usable."""

    @abstractmethod
    def extract(self, image: Image.Image, image_path: str = "") -> OCRResult:
        """Run OCR on a PIL Image and return an OCRResult."""
