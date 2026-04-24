"""Convert PDF pages to PNG images using PyMuPDF."""

import logging
from pathlib import Path

from PIL import Image

logger = logging.getLogger(__name__)


def pdf_to_images(pdf_path: Path, dpi: int = 300) -> list[tuple[int, Image.Image]]:
    """Convert all pages of a PDF to PIL Images.

    Returns a list of (page_number, image) tuples (1-based page numbers).
    """
    try:
        import fitz  # PyMuPDF
    except ImportError as exc:
        raise RuntimeError(
            "PyMuPDF is not installed. Run: pip install PyMuPDF"
        ) from exc

    doc = fitz.open(str(pdf_path))
    zoom = dpi / 72  # 72 is PDF base DPI
    matrix = fitz.Matrix(zoom, zoom)

    results: list[tuple[int, Image.Image]] = []
    for page_index in range(len(doc)):
        page = doc[page_index]
        pixmap = page.get_pixmap(matrix=matrix, alpha=False)
        img = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
        results.append((page_index + 1, img))
        logger.debug(
            "Converted page %d of %s (%dx%d px)",
            page_index + 1,
            pdf_path.name,
            pixmap.width,
            pixmap.height,
        )

    doc.close()
    return results


def save_images(
    images: list[tuple[int, Image.Image]],
    pdf_path: Path,
    output_dir: Path,
) -> list[Path]:
    """Save (page_number, image) tuples to PNG files.

    Files are named ``{stem}_page_{n}.png`` inside *output_dir*.
    Returns the list of saved paths.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    stem = pdf_path.stem

    for page_num, img in images:
        out_path = output_dir / f"{stem}_page_{page_num}.png"
        img.save(out_path, format="PNG")
        saved.append(out_path)
        logger.debug("Saved %s", out_path)

    return saved
