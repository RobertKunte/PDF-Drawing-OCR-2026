"""HTML comparison report — one section per page, engines side-by-side."""

import base64
import io
import logging
from pathlib import Path

from jinja2 import Template
from PIL import Image

from ..engines.base import OCRResult

logger = logging.getLogger(__name__)


_TEMPLATE = Template(
    """<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<title>{{ title }}</title>
<style>
  body { font-family: -apple-system, Segoe UI, Roboto, sans-serif; margin: 2rem; color: #222; }
  h1 { margin-bottom: 0.2rem; }
  .meta { color: #666; margin-bottom: 2rem; }
  .page { border: 1px solid #ddd; border-radius: 6px; padding: 1rem; margin-bottom: 2rem; }
  .page h2 { margin-top: 0; }
  .row { display: grid; grid-template-columns: minmax(280px, 1fr) 3fr; gap: 1.5rem; }
  .thumb img { max-width: 100%; height: auto; border: 1px solid #ccc; }
  .engines { display: grid; grid-template-columns: repeat({{ engine_count }}, 1fr); gap: 1rem; }
  .engine { border: 1px solid #e5e5e5; border-radius: 4px; padding: 0.75rem; background: #fafafa; }
  .engine h3 { margin: 0 0 0.4rem; font-size: 1rem; color: #0366d6; }
  .stats { font-size: 0.85rem; color: #555; margin-bottom: 0.5rem; }
  pre { white-space: pre-wrap; word-break: break-word; background: #fff; border: 1px solid #eee;
        padding: 0.5rem; font-size: 0.85rem; max-height: 400px; overflow: auto; margin: 0; }
</style>
</head>
<body>
  <h1>{{ title }}</h1>
  <div class="meta">{{ page_count }} Seite(n), {{ engine_count }} Engine(s): {{ engine_names|join(', ') }}</div>
  {% for page in pages %}
  <div class="page">
    <h2>{{ page.label }}</h2>
    <div class="row">
      <div class="thumb">
        {% if page.image_data_uri %}<img src="{{ page.image_data_uri }}" alt="{{ page.label }}">
        {% else %}<em>Bild nicht gefunden</em>{% endif %}
      </div>
      <div class="engines">
        {% for r in page.results %}
        <div class="engine">
          <h3>{{ r.engine_name }}</h3>
          <div class="stats">
            {{ "%.2f"|format(r.processing_time) }}s
            {% if r.confidence is not none %}&middot; Konfidenz {{ "%.1f"|format(r.confidence) }}%{% endif %}
            {% if r.metadata.get("word_count") is not none %}&middot; {{ r.metadata["word_count"] }} Zeilen{% endif %}
          </div>
          <pre>{{ r.raw_text }}</pre>
        </div>
        {% endfor %}
      </div>
    </div>
  </div>
  {% endfor %}
</body>
</html>
"""
)


def _encode_image(image_path: str, max_px: int = 900) -> str | None:
    """Load image, downsample, return data URI. None if file missing."""
    p = Path(image_path)
    if not p.is_file():
        return None
    img = Image.open(p)
    if img.mode != "RGB":
        img = img.convert("RGB")
    if max(img.width, img.height) > max_px:
        img.thumbnail((max_px, max_px), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def write_html_report(
    results: list[OCRResult],
    out_path: Path,
    title: str = "OCR Vergleich",
) -> None:
    """Group results by image_path and render an HTML comparison report."""
    # Preserve insertion order (first engine that wrote a page keeps its slot).
    pages: dict[str, list[OCRResult]] = {}
    engine_order: list[str] = []
    for r in results:
        pages.setdefault(r.image_path, []).append(r)
        if r.engine_name not in engine_order:
            engine_order.append(r.engine_name)

    rendered_pages = []
    for image_path, page_results in pages.items():
        label = Path(image_path).name or "(unbenannt)"
        rendered_pages.append(
            {
                "label": label,
                "image_data_uri": _encode_image(image_path),
                "results": page_results,
            }
        )

    html = _TEMPLATE.render(
        title=title,
        page_count=len(rendered_pages),
        engine_count=len(engine_order) or 1,
        engine_names=engine_order,
        pages=rendered_pages,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    logger.info("HTML report written to %s", out_path)
