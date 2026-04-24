"""Ollama VLM engine — uses a locally running Ollama server."""

import io
import logging
import time
from urllib.error import URLError
from urllib.request import urlopen

from PIL import Image

from .base import OCREngine, OCRResult

logger = logging.getLogger(__name__)

_DEFAULT_PROMPT = (
    "Extract all text from this technical engineering drawing. "
    "Return only the recognized text, preserve layout where possible. "
    "The drawing may contain German text."
)


class OllamaVLMEngine(OCREngine):
    def __init__(
        self,
        model: str = "qwen2.5vl:7b",
        base_url: str = "http://localhost:11434",
        prompt: str = _DEFAULT_PROMPT,
        max_px: int = 800,
        num_ctx: int = 2048,
    ) -> None:
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._prompt = prompt
        self._max_px = max_px
        self._num_ctx = num_ctx

    def name(self) -> str:
        return f"ollama/{self._model}"

    # ------------------------------------------------------------------
    # Availability checks — three levels, each with a clear error message
    # ------------------------------------------------------------------

    def _server_reachable(self) -> bool:
        try:
            urlopen(f"{self._base_url}/api/tags", timeout=3)
            return True
        except Exception:
            return False

    def _model_available(self) -> bool:
        """Return True if the model is already pulled locally."""
        try:
            import ollama
            models = ollama.list()
            names = [m.model for m in models.models]
            # Exact match first, then prefix match (handles quantized variants)
            # Also strip dashes for fuzzy comparison (qwen2.5-vl == qwen2.5vl)
            def _normalize(s: str) -> str:
                return s.split(":")[0].replace("-", "").lower()
            target = _normalize(self._model)
            return any(
                n == self._model or _normalize(n) == target
                for n in names
            )
        except Exception:
            return False

    def is_available(self) -> bool:
        try:
            import ollama  # noqa: F401
        except ImportError:
            return False
        return self._server_reachable()

    def availability_message(self) -> str:
        """Human-readable status — used by CLI and notebook."""
        try:
            import ollama  # noqa: F401
        except ImportError:
            return "NOT AVAILABLE — pip install ollama"

        if not self._server_reachable():
            return (
                f"NOT AVAILABLE — Ollama server not reachable at {self._base_url}\n"
                "  Start it with: ollama serve"
            )

        if not self._model_available():
            return (
                f"NOT AVAILABLE — model '{self._model}' not pulled yet\n"
                f"  Download with: ollama pull {self._model}"
            )

        return "OK"

    # ------------------------------------------------------------------
    # OCR
    # ------------------------------------------------------------------

    def _image_to_bytes(self, image: Image.Image, max_px: int = 1024) -> bytes:
        """Resize to max_px on the long edge and return raw PNG bytes."""
        if max(image.width, image.height) > max_px:
            image = image.copy()
            image.thumbnail((max_px, max_px), Image.LANCZOS)
            logger.debug("Resized image to %dx%d for Ollama", image.width, image.height)
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        return buf.getvalue()

    def extract(self, image: Image.Image, image_path: str = "") -> OCRResult:
        import ollama

        img_bytes = self._image_to_bytes(image, max_px=self._max_px)

        start = time.perf_counter()
        response = ollama.chat(
            model=self._model,
            messages=[
                {
                    "role": "user",
                    "content": self._prompt,
                    "images": [img_bytes],
                }
            ],
            options={"num_ctx": self._num_ctx},
        )
        elapsed = time.perf_counter() - start

        raw_text: str = response.message.content.strip()

        logger.debug(
            "Ollama %s finished in %.2fs, %d chars",
            self._model,
            elapsed,
            len(raw_text),
        )

        return OCRResult(
            engine_name=self.name(),
            image_path=image_path,
            raw_text=raw_text,
            confidence=None,  # VLMs don't expose token-level confidence
            processing_time=elapsed,
            metadata={
                "model": self._model,
                "prompt_tokens": getattr(response, "prompt_eval_count", None),
                "response_tokens": getattr(response, "eval_count", None),
            },
        )
