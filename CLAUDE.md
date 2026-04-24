# CLAUDE.md — Project Instructions for Claude Code

## Project: drawing-ocr — OCR-Vergleichstool für technische Zeichnungen

### Ziel
Ein modulares Python-CLI-Tool, das PDF-Zeichnungen (technische/Engineering Drawings) per OCR ausliest und verschiedene OCR-Modelle vergleichbar macht. Läuft lokal auf einem Laptop ohne GPU (32GB RAM, CPU-only). Batch-Verarbeitung ganzer Ordnerstrukturen.

### Kernprinzipien
- **Modular**: Jede OCR-Engine ist ein eigenes Modul mit identischem Interface
- **Lokal**: Kein Cloud-API-Call, alles offline nach initialem Model-Download
- **Vergleichbar**: Gleiche Bilder durch alle Engines, Ergebnisse nebeneinander
- **Einfach**: CLI-first, keine GUI nötig, YAML-Config

---

## Projektstruktur

```
drawing-ocr/
├── CLAUDE.md              # Diese Datei
├── README.md              # Setup-Anleitung für Endnutzer
├── pyproject.toml          # Python-Projekt mit uv/pip
├── config.yaml            # Konfiguration (Modellauswahl, Pfade)
├── src/
│   └── drawing_ocr/
│       ├── __init__.py
│       ├── cli.py              # CLI Entry Point (click oder argparse)
│       ├── config.py           # YAML Config laden
│       ├── pipeline/
│       │   ├── __init__.py
│       │   ├── pdf_converter.py    # PDF → PNG (PyMuPDF/fitz)
│       │   ├── folder_crawler.py   # Rekursiver Ordner-Walk, findet alle PDFs
│       │   └── result_writer.py    # Ergebnisse als JSON + CSV + HTML-Report
│       ├── engines/
│       │   ├── __init__.py
│       │   ├── base.py            # Abstract Base Class für alle Engines
│       │   ├── tesseract.py       # Tesseract OCR (Baseline)
│       │   ├── ollama_vlm.py      # Ollama-basierte VLMs (Qwen2.5-VL, etc.)
│       │   └── paddleocr.py       # PaddleOCR (traditional, CPU)
│       └── compare/
│           ├── __init__.py
│           └── reporter.py        # HTML-Vergleichsreport generieren
├── tests/
│   ├── test_drawings/         # Hier kommen die 3 Test-PDFs rein
│   └── test_engines.py
├── output/                    # Generierte Ergebnisse (gitignored)
└── .gitignore
```

---

## Technische Details

### Engine Base Class (engines/base.py)

```python
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from PIL import Image

@dataclass
class OCRResult:
    engine_name: str
    image_path: str
    raw_text: str              # Vollständiger erkannter Text
    confidence: float | None   # Durchschnittliche Konfidenz (wenn verfügbar)
    processing_time: float     # Sekunden
    metadata: dict             # Engine-spezifische Zusatzinfos

class OCREngine(ABC):
    @abstractmethod
    def name(self) -> str:
        """Eindeutiger Name der Engine"""
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Prüft ob die Engine installiert/verfügbar ist"""
        pass

    @abstractmethod
    def extract(self, image: Image.Image) -> OCRResult:
        """Führt OCR auf einem PIL Image aus"""
        pass
```

### Engine-Implementierungen

#### 1. Tesseract (Baseline)
- Package: `pytesseract`
- Systemabhängigkeit: `tesseract-ocr` muss installiert sein
- Sprache: `deu+eng` (konfigurierbar)
- Gibt Konfidenz-Werte zurück

#### 2. Ollama VLM
- Nutzt `ollama` Python-Package oder HTTP API (localhost:11434)
- Modelle: `qwen2.5-vl:7b` (empfohlen), alternativ `llava`, `minicpm-v`
- Prompt: "Extract all text from this technical engineering drawing. Return only the recognized text, preserve layout where possible."
- Bild wird als base64 übergeben
- Läuft auf CPU mit 32GB RAM (4-bit quantisiert)
- WICHTIG: Prüfe zuerst ob Ollama läuft (`ollama list`), gib klare Fehlermeldung wenn nicht

#### 3. PaddleOCR (Traditional)
- Package: `paddleocr` (nicht PaddleOCR-VL, das braucht GPU)
- CPU-fähig, schnell
- Gibt Bounding Boxes + Text + Confidence zurück
- Sprache: `de` und `en`

### PDF-Konvertierung (pipeline/pdf_converter.py)
- Library: `PyMuPDF` (import fitz)
- DPI: 300 (konfigurierbar in config.yaml)
- Output: PNG pro Seite
- Benennung: `{original_name}_page_{n}.png`

### Folder Crawler (pipeline/folder_crawler.py)
- Rekursiv alle `.pdf` Dateien finden
- Relative Pfadstruktur im Output beibehalten
- Option: nur bestimmte Unterordner, Dateifilter per Glob

### Vergleichs-Report (compare/reporter.py)
- HTML-Datei mit:
  - Originalbild (eingebettet als base64 oder als relativer Pfad)
  - Erkannter Text pro Engine nebeneinander
  - Processing Time pro Engine
  - Farbliche Hervorhebung von Unterschieden (optional, nice-to-have)

### Config (config.yaml)

```yaml
# Welche Engines aktiviert sind
engines:
  tesseract:
    enabled: true
    lang: "deu+eng"
  ollama:
    enabled: true
    model: "qwen2.5-vl:7b"
    base_url: "http://localhost:11434"
  paddleocr:
    enabled: true
    lang: "de"

# PDF-Konvertierung
pdf:
  dpi: 300

# Pfade
paths:
  input: "./tests/test_drawings"
  output: "./output"
```

---

## CLI Commands

```bash
# Einzelnes PDF verarbeiten mit allen aktiven Engines
drawing-ocr process drawing.pdf

# Einzelnes PDF mit spezifischer Engine
drawing-ocr process drawing.pdf --engine tesseract

# Ganzen Ordner verarbeiten
drawing-ocr batch ./drawings/

# Vergleichs-Report erstellen
drawing-ocr compare drawing.pdf --output report.html

# Verfügbare Engines anzeigen
drawing-ocr engines
```

---

## Implementierungs-Reihenfolge

### Phase 1: Grundgerüst
1. Projekt-Setup mit pyproject.toml
2. Config laden (config.py)
3. PDF → PNG Konvertierung (pdf_converter.py)
4. Base Engine Class
5. CLI Grundgerüst

### Phase 2: Tesseract Baseline
1. Tesseract Engine implementieren
2. `process` Command für einzelne PDFs
3. JSON Output der Ergebnisse

### Phase 3: Ollama Integration
1. Ollama Engine implementieren
2. Availability Check (ist Ollama installiert? Läuft der Server? Ist das Modell da?)
3. Hilfreiche Fehlermeldungen mit Setup-Anweisungen

### Phase 4: PaddleOCR
1. PaddleOCR Engine implementieren
2. Bounding-Box Informationen mit erfassen

### Phase 5: Vergleich & Batch
1. compare Command mit HTML-Report
2. batch Command mit Folder Crawler
3. CSV-Export der Ergebnisse

---

## Abhängigkeiten

```
# Core
PyMuPDF          # PDF → Bilder
Pillow           # Bildverarbeitung
click            # CLI
pyyaml           # Config
jinja2           # HTML Report Templates

# Engines
pytesseract      # Tesseract Wrapper
ollama           # Ollama Python Client
paddleocr        # PaddleOCR (CPU Version)

# Dev
pytest
```

## Systemvoraussetzungen
- Python 3.11+
- Tesseract OCR installiert (`brew install tesseract` / `apt install tesseract-ocr tesseract-ocr-deu`)
- Ollama installiert und laufend (`ollama serve`, dann `ollama pull qwen2.5-vl:7b`)
- 32GB RAM empfohlen für Ollama VLM Modelle

---

## Wichtige Hinweise für Claude Code

- **Kein GPU-Code**: Alles muss auf CPU laufen. Kein `torch.cuda`, kein `.to("cuda")`
- **Fehlertoleranz**: Wenn eine Engine nicht verfügbar ist, überspringen und warnen, nicht crashen
- **Deutsche Zeichnungen**: Die Test-PDFs enthalten deutschen Text (Schriftköpfe, Maße, Toleranzen)
- **Encoding**: UTF-8 überall, deutsche Sonderzeichen müssen funktionieren
- **Logging**: `logging` Modul verwenden, nicht print()
- **Type Hints**: Überall verwenden
- **Tests**: Mindestens für pdf_converter und die Engine Base Class
