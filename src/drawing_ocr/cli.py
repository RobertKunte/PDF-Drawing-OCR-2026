"""CLI entry point for drawing-ocr."""

import logging
import sys
from pathlib import Path

import click

from .config import load_config
from .engines.base import OCRResult
from .engines.tesseract import TesseractEngine
from .engines.ollama_vlm import OllamaVLMEngine
from .engines.paddleocr import PaddleOCREngine
from .engines.rapidocr import RapidOCREngine
from .pipeline.pdf_converter import pdf_to_images, save_images
from .pipeline.folder_crawler import find_pdfs
from .pipeline.result_writer import write_json, write_csv
from .compare.reporter import write_html_report

logger = logging.getLogger("drawing_ocr")


def _setup_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
        level=level,
        stream=sys.stderr,
    )


def _build_engines(cfg: dict) -> list:
    engines = []
    eng_cfg = cfg.get("engines", {})

    if eng_cfg.get("tesseract", {}).get("enabled", False):
        tcfg = eng_cfg["tesseract"]
        engine = TesseractEngine(lang=tcfg.get("lang", "deu+eng"), psm=tcfg.get("psm", 3))
        if engine.is_available():
            engines.append(engine)
        else:
            click.echo(
                "WARNING: Tesseract is not available. "
                "Install it with: apt install tesseract-ocr tesseract-ocr-deu",
                err=True,
            )

    if eng_cfg.get("ollama", {}).get("enabled", False):
        ocfg = eng_cfg["ollama"]
        engine = OllamaVLMEngine(
            model=ocfg.get("model", "qwen2.5vl:3b"),
            base_url=ocfg.get("base_url", "http://localhost:11434"),
            prompt=ocfg.get("prompt", ""),
            max_px=ocfg.get("max_px", 800),
            num_ctx=ocfg.get("num_ctx", 2048),
        )
        msg = engine.availability_message()
        if msg == "OK":
            engines.append(engine)
        else:
            click.echo(f"WARNING: Ollama — {msg}", err=True)

    if eng_cfg.get("paddleocr", {}).get("enabled", False):
        pcfg = eng_cfg["paddleocr"]
        engine = PaddleOCREngine(lang=pcfg.get("lang", "en"))
        if engine.is_available():
            engines.append(engine)
        else:
            click.echo(
                "WARNING: PaddleOCR not available. "
                "Install with: pip install paddleocr paddlepaddle",
                err=True,
            )

    if eng_cfg.get("rapidocr", {}).get("enabled", False):
        rcfg = eng_cfg["rapidocr"]
        engine = RapidOCREngine(
            lang=rcfg.get("lang", "en"),
            use_textline_orientation=rcfg.get("use_textline_orientation", True),
        )
        if engine.is_available():
            engines.append(engine)
        else:
            click.echo(
                "WARNING: RapidOCR not available. "
                "Install with: pip install rapidocr-onnxruntime",
                err=True,
            )

    return engines


def _process_pdf(
    pdf_path: Path,
    engines: list,
    output_dir: Path,
    dpi: int,
    save_png: bool,
) -> list[OCRResult]:
    """Convert PDF pages and run all engines. Returns all results."""
    click.echo(f"Processing: {pdf_path}")
    pages = pdf_to_images(pdf_path, dpi=dpi)

    png_dir = output_dir / pdf_path.stem / "pages"
    saved_paths = save_images(pages, pdf_path, png_dir) if save_png else []

    all_results: list[OCRResult] = []
    for page_num, image in pages:
        img_label = str(png_dir / f"{pdf_path.stem}_page_{page_num}.png")
        for engine in engines:
            click.echo(f"  Page {page_num} — {engine.name()} ...", nl=False)
            result = engine.extract(image, image_path=img_label)
            click.echo(
                f" done ({result.processing_time:.1f}s"
                + (f", conf={result.confidence:.0f}%" if result.confidence else "")
                + ")"
            )
            all_results.append(result)

    return all_results


@click.group()
@click.option("--config", "config_path", default=None, help="Path to config.yaml")
@click.option("-v", "--verbose", is_flag=True, help="Enable debug logging")
@click.pass_context
def main(ctx: click.Context, config_path: str | None, verbose: bool) -> None:
    """drawing-ocr — OCR comparison tool for technical engineering drawings."""
    _setup_logging(verbose)
    cfg_file = Path(config_path) if config_path else None
    ctx.ensure_object(dict)
    ctx.obj["cfg"] = load_config(cfg_file)


@main.command()
def engines() -> None:
    """List all configured engines and their availability."""
    # We load config independently here so this command works standalone
    cfg = load_config()
    ecfg = cfg.get("engines", {})

    candidates = [
        TesseractEngine(ecfg.get("tesseract", {}).get("lang", "deu+eng")),
        OllamaVLMEngine(
            model=ecfg.get("ollama", {}).get("model", "qwen2.5-vl:7b"),
            base_url=ecfg.get("ollama", {}).get("base_url", "http://localhost:11434"),
        ),
    ]
    for engine in candidates:
        if hasattr(engine, "availability_message"):
            status = engine.availability_message()
        else:
            status = "OK" if engine.is_available() else "NOT AVAILABLE"
        click.echo(f"  {engine.name():30s} {status}")


@main.command()
@click.argument("pdf_file", type=click.Path(exists=True, path_type=Path))
@click.option("--engine", "engine_filter", default=None, help="Use only this engine")
@click.option("--output", "output_dir", default=None, help="Output directory")
@click.option("--save-png/--no-save-png", default=True, help="Save converted PNGs")
@click.pass_context
def process(
    ctx: click.Context,
    pdf_file: Path,
    engine_filter: str | None,
    output_dir: str | None,
    save_png: bool,
) -> None:
    """Run OCR on a single PDF with all active engines."""
    cfg = ctx.obj["cfg"]
    out = Path(output_dir) if output_dir else Path(cfg["paths"]["output"])
    dpi = cfg["pdf"]["dpi"]

    engines_list = _build_engines(cfg)
    if engine_filter:
        engines_list = [e for e in engines_list if e.name() == engine_filter]
        if not engines_list:
            click.echo(f"ERROR: Engine '{engine_filter}' not available.", err=True)
            sys.exit(1)

    if not engines_list:
        click.echo("ERROR: No engines available.", err=True)
        sys.exit(1)

    results = _process_pdf(pdf_file, engines_list, out, dpi, save_png)

    # Write results
    stem = pdf_file.stem
    result_dir = out / stem
    write_json(results, result_dir / "results.json")
    write_csv(results, result_dir / "results.csv")
    click.echo(f"\nResults written to {result_dir}/")


@main.command()
@click.argument("pdf_file", type=click.Path(exists=True, path_type=Path))
@click.option("--output", "output_file", default=None, help="HTML output path")
@click.pass_context
def compare(
    ctx: click.Context,
    pdf_file: Path,
    output_file: str | None,
) -> None:
    """Run all engines on a PDF and write an HTML comparison report."""
    cfg = ctx.obj["cfg"]
    out_root = Path(cfg["paths"]["output"])
    dpi = cfg["pdf"]["dpi"]

    engines_list = _build_engines(cfg)
    if not engines_list:
        click.echo("ERROR: No engines available.", err=True)
        sys.exit(1)

    results = _process_pdf(pdf_file, engines_list, out_root, dpi, save_png=True)

    pdf_out = out_root / pdf_file.stem
    write_json(results, pdf_out / "results.json")
    write_csv(results, pdf_out / "results.csv")

    html_path = Path(output_file) if output_file else pdf_out / "report.html"
    write_html_report(results, html_path, title=f"OCR Vergleich: {pdf_file.name}")
    click.echo(f"\nReport written to {html_path}")


@main.command()
@click.argument("input_dir", type=click.Path(exists=True, path_type=Path))
@click.option("--output", "output_dir", default=None, help="Output directory")
@click.option("--engine", "engine_filter", default=None, help="Use only this engine")
@click.pass_context
def batch(
    ctx: click.Context,
    input_dir: Path,
    output_dir: str | None,
    engine_filter: str | None,
) -> None:
    """Run OCR on all PDFs in a directory tree."""
    cfg = ctx.obj["cfg"]
    out = Path(output_dir) if output_dir else Path(cfg["paths"]["output"])
    dpi = cfg["pdf"]["dpi"]

    engines_list = _build_engines(cfg)
    if engine_filter:
        engines_list = [e for e in engines_list if e.name() == engine_filter]

    if not engines_list:
        click.echo("ERROR: No engines available.", err=True)
        sys.exit(1)

    pdfs = find_pdfs(input_dir)
    if not pdfs:
        click.echo(f"No PDF files found in {input_dir}")
        return

    all_results: list[OCRResult] = []
    for pdf_path in pdfs:
        results = _process_pdf(pdf_path, engines_list, out, dpi, save_png=True)
        all_results.extend(results)

        stem = pdf_path.stem
        result_dir = out / stem
        write_json(results, result_dir / "results.json")
        write_csv(results, result_dir / "results.csv")

    click.echo(f"\nBatch complete: {len(pdfs)} PDF(s) processed.")
    write_csv(all_results, out / "all_results.csv")
    click.echo(f"Combined CSV written to {out}/all_results.csv")
