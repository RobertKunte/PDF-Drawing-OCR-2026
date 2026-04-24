"""Tests for PDF converter and OCR engine base class."""

import sys
from pathlib import Path

import pytest
from PIL import Image

# Make sure the src layout is importable when running pytest directly
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from drawing_ocr.engines.base import OCREngine, OCRResult
from drawing_ocr.pipeline.pdf_converter import pdf_to_images


TEST_DRAWINGS = Path(__file__).parent / "test-drawings"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def any_test_pdf() -> Path:
    pdfs = sorted(TEST_DRAWINGS.glob("*.pdf"))
    if not pdfs:
        pytest.skip("No test PDFs found in tests/test-drawings/")
    return pdfs[0]


@pytest.fixture()
def first_page_image(any_test_pdf: Path) -> Image.Image:
    pages = pdf_to_images(any_test_pdf, dpi=150)  # low DPI for fast tests
    assert pages, "PDF produced no pages"
    return pages[0][1]


# ---------------------------------------------------------------------------
# PDF converter tests
# ---------------------------------------------------------------------------

class TestPdfConverter:
    def test_returns_list_of_tuples(self, any_test_pdf: Path) -> None:
        pages = pdf_to_images(any_test_pdf, dpi=72)
        assert isinstance(pages, list)
        assert len(pages) >= 1
        page_num, img = pages[0]
        assert page_num == 1
        assert isinstance(img, Image.Image)

    def test_image_is_rgb(self, any_test_pdf: Path) -> None:
        pages = pdf_to_images(any_test_pdf, dpi=72)
        _, img = pages[0]
        assert img.mode == "RGB"

    def test_higher_dpi_gives_larger_image(self, any_test_pdf: Path) -> None:
        low = pdf_to_images(any_test_pdf, dpi=72)[0][1]
        high = pdf_to_images(any_test_pdf, dpi=150)[0][1]
        assert high.width > low.width
        assert high.height > low.height


# ---------------------------------------------------------------------------
# OCREngine base class contract
# ---------------------------------------------------------------------------

class ConcreteEngine(OCREngine):
    """Minimal concrete engine for testing the ABC contract."""

    def name(self) -> str:
        return "dummy"

    def is_available(self) -> bool:
        return True

    def extract(self, image: Image.Image, image_path: str = "") -> OCRResult:
        return OCRResult(
            engine_name=self.name(),
            image_path=image_path,
            raw_text="test",
            confidence=99.0,
            processing_time=0.001,
        )


class TestOCREngineBase:
    def test_concrete_engine_can_be_instantiated(self) -> None:
        engine = ConcreteEngine()
        assert engine.is_available()

    def test_extract_returns_ocr_result(self, first_page_image: Image.Image) -> None:
        engine = ConcreteEngine()
        result = engine.extract(first_page_image, image_path="/tmp/test.png")
        assert isinstance(result, OCRResult)
        assert result.engine_name == "dummy"
        assert result.raw_text == "test"

    def test_ocr_result_defaults(self) -> None:
        r = OCRResult(
            engine_name="x",
            image_path="",
            raw_text="",
            confidence=None,
            processing_time=0.0,
        )
        assert r.metadata == {}


# ---------------------------------------------------------------------------
# Tesseract engine (skipped if not installed)
# ---------------------------------------------------------------------------

class TestTesseractEngine:
    @pytest.fixture()
    def engine(self):
        from drawing_ocr.engines.tesseract import TesseractEngine

        e = TesseractEngine(lang="deu+eng")
        if not e.is_available():
            pytest.skip("Tesseract not installed")
        return e

    def test_name(self, engine) -> None:
        assert engine.name() == "tesseract"

    def test_extract_returns_result(self, engine, first_page_image: Image.Image) -> None:
        result = engine.extract(first_page_image, image_path="test.png")
        assert isinstance(result, OCRResult)
        assert result.engine_name == "tesseract"
        assert isinstance(result.raw_text, str)
        assert result.processing_time > 0

    def test_confidence_in_range(self, engine, first_page_image: Image.Image) -> None:
        result = engine.extract(first_page_image)
        if result.confidence is not None:
            assert 0.0 <= result.confidence <= 100.0
