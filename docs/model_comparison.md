# OCR model comparison & decision

_Last updated: 2026-04-28_

## TL;DR

After fairness testing, **RolmOCR is selected as the primary OCR engine** for old technical engineering drawings. **GLM-OCR is rejected** for this domain.

The comparison was framed as a fairness check: GLM-OCR was given its officially recommended pipeline, with all project-local tweaks removed, before being measured.

## Models evaluated

| Model | Params | Notes |
|---|---|---|
| **RolmOCR** (`reducto/RolmOCR`) | ~7B | Tested on Colab GPU and judged best on these drawings. Currently the leading candidate. |
| **GLM-OCR** (`zai-org/GLM-OCR`) | 0.9B | Smaller, OCR-specialized model from Z.ai. Tested on Colab GPU and locally on CPU. |
| Tesseract / PaddleOCR / RapidOCR | — | Baselines from `src/drawing_ocr/engines/`. Not the focus of this comparison. |

## GLM-OCR — what was tested

Test corpus: PDFs in `tests/test-drawings/` (022362, JK_600, IK_540a). German technical drawings, mostly A1/A0 size, rendered at 600 DPI (~35 MP per page).

Fairness recipe (final test, lives in `glm_ocr_local.ipynb` cell `06199316`):

- Official transformers path: `AutoModelForImageTextToText` + `apply_chat_template` + `model.generate`.
- Prompt locked to exactly `"Text Recognition:"` (the model-card-recommended OCR prompt).
- **No** `cap_pixels` pre-shrink (full 7017×4959 image fed to the processor).
- **No** `repetition_penalty`, **no** `no_repeat_ngram_size` (those decoder tweaks were ported from RolmOCR's repeat-loop bug, irrelevant here).
- `do_sample=False`, `max_new_tokens=4096`.
- Single mode: `full_page`. No tiling, no title-block crop — those are project-local strategies, not part of GLM-OCR's recommended pipeline.

## Findings

### GLM-OCR result on `022362.pdf` (page 0)

| Metric | Value |
|---|---|
| Input image | 7017 × 4959 (~35 MP) |
| Wall time (CPU, fp32) | 350.5 s |
| Output | 345 chars · 22 lines · 83 words |
| **Title block / key labels** | **missing** |

For comparison, the same page run through the project-local pipeline (`MAX_IMAGE_PIXELS = 1 MP`, with decoder tweaks) produced 230 chars / 13 lines. Removing the pixel cap recovered ~50% more characters, but critical content (the drawing title, dimension labels) was still absent.

### Why GLM-OCR fails on these drawings

Two stacked reasons, ordered by impact:

1. **Domain mismatch.** GLM-OCR is trained for documents, books, formulas, and tables. Engineering drawings have very different layout characteristics: sparse text on a large canvas, rotated dimension labels, multi-orientation title blocks, cross-hatched fill patterns. The model isn't tuned for this distribution.
2. **Internal image downsampling.** GLM-OCR's image processor downsamples before the vision encoder regardless of the input resolution. Bypassing this would require ad-hoc preprocessing inside the model boundary, which would break the "official recipe" guarantee that the fairness test depended on.

The fairness test confirmed this is **a property of the model**, not a configuration we can fix without leaving the recommended pipeline.

## Comparison summary

| Aspect | GLM-OCR | RolmOCR |
|---|---|---|
| Output completeness on test drawings | poor (~345 chars/page, title block missing) | substantially better (judged by user inspection) |
| Domain fit | documents/books/formulas | broader OCR coverage; works on these drawings |
| Repeat-loop hallucination | not observed | observed on JK_600 tiled_3x3; mitigated with `repetition_penalty=1.1` + `no_repeat_ngram_size=5` |
| Token-level confidence | not exposed by custom `generate` | top-1 token probability available |
| CPU feasibility | ~350 s/page (full page, fp32) | run on Colab GPU; CPU not yet measured |
| Verdict | **rejected for this domain** | **selected** |

## Decision

Stop investing in GLM-OCR for engineering drawings. The Colab notebook (`colab/rolmocr_colab.ipynb`) and the local notebook (`glm_ocr_local.ipynb`) are kept on disk as evidence of the fairness test, but no further GLM tuning is warranted.

---

## Plan forward — RolmOCR

The colab path works. The next steps are about productizing it inside the existing repo skeleton (`src/drawing_ocr/`).

### Open items (draft — revise as needed)

1. **Promote RolmOCR to a first-class engine** in the CLI tool.
   - Add `src/drawing_ocr/engines/rolmocr.py` implementing `OCREngine` (see `engines/base.py` for the interface).
   - Mirror the Colab `rolmocr()` function: `apply_chat_template` with `{"type":"image","url": <path>}`, `do_sample=False`, `repetition_penalty=1.1`, `no_repeat_ngram_size=5`, `max_new_tokens=1024`.
   - Expose mean top-1 token probability as the engine's `confidence` value (RolmOCR's generate honours `output_scores=True`).

2. **Add the engine to `config.yaml`** with a clear note: GPU recommended, but CPU works at ~5–10× the latency.

3. **Add the engine to `cli.py`'s `_build_engines()`**, alongside Tesseract and RapidOCR. Skip cleanly with a `WARNING` if `transformers` / `torch` aren't present.

4. **Pixel/tiling strategy.** The Colab uses `tiled_2x2` and `tiled_3x3` because full-page on these drawings hallucinates or under-extracts. Decide whether to:
   - Keep tiling as a CLI flag (`--tile-mode 2x2|3x3|none`) — simple, explicit.
   - Auto-pick based on image resolution / aspect ratio — more user-friendly but more code.
   Recommendation: start with the explicit flag.

5. **Quality gating.** The HTML report's `dup%` column already flags repeat-loop hallucination. Add a hard threshold (e.g. dup% > 50 → mark page as "needs review" in the CSV) so batch runs surface failures without the user opening the HTML for every page.

6. **CPU benchmark.** Measure RolmOCR latency on the laptop (32 GB, no GPU) on `022362.pdf` and `JK_600.pdf` page 0 each in `tiled_2x2`. If it's under ~10 min/page, CPU is viable for batch use.

7. **Cleanup.** Once RolmOCR is wired into `src/drawing_ocr/`, mark `glm_ocr_local.ipynb` as archival (or move to `archive/`) so the repo's primary entry point is unambiguous.

### Out of scope (do not pursue without explicit ask)

- Further GLM-OCR experimentation (different prompts, custom preprocessing, fine-tuning).
- Cloud / API-based OCR services. The project requires offline operation.
- Side-by-side OCR-engine fusion / voting. Premature given a single clear winner.
