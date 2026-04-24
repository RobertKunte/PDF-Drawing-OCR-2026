# drawing-ocr

OCR-Vergleichstool für technische Zeichnungen. Vergleicht verschiedene OCR-Engines auf PDF-Zeichnungen — lokal, ohne Cloud.

## Features

- **Multi-Engine**: Tesseract (Baseline) vs. Ollama VLMs (Qwen2.5-VL) vs. PaddleOCR
- **Batch-Verarbeitung**: Rekursiv ganze Ordnerstrukturen verarbeiten
- **Vergleichs-Report**: HTML-Report mit Bild + erkanntem Text pro Engine
- **Rein lokal**: Kein Cloud-API, läuft auf Laptop mit 32GB RAM (CPU)
- **Modular**: Einfach weitere Engines hinzufügen

## Schnellstart

### 1. Voraussetzungen installieren

```bash
# Tesseract OCR
# macOS:
brew install tesseract tesseract-lang
# Ubuntu/Debian:
sudo apt install tesseract-ocr tesseract-ocr-deu

# Ollama (optional, für VLM-Modelle)
# https://ollama.com/download
ollama pull qwen2.5-vl:7b
```

### 2. Projekt installieren

```bash
git clone https://github.com/YOUR_USER/drawing-ocr.git
cd drawing-ocr
pip install -e .
```

### 3. Loslegen

```bash
# Einzelnes PDF mit allen Engines
drawing-ocr process meine_zeichnung.pdf

# Vergleichs-Report
drawing-ocr compare meine_zeichnung.pdf --output report.html

# Ganzen Ordner verarbeiten
drawing-ocr batch ./zeichnungen/
```

## Unterstützte Engines

| Engine | Typ | GPU nötig? | Qualität auf Zeichnungen |
|--------|-----|------------|--------------------------|
| Tesseract | Traditional OCR | Nein | Baseline (schwach) |
| PaddleOCR | Traditional OCR | Nein | Mittel |
| Ollama/Qwen2.5-VL | Vision Language Model | Nein (CPU, langsam) | Gut bis sehr gut |

## Konfiguration

Einstellungen in `config.yaml`:

```yaml
engines:
  tesseract:
    enabled: true
    lang: "deu+eng"
  ollama:
    enabled: true
    model: "qwen2.5-vl:7b"
  paddleocr:
    enabled: true
    lang: "de"

pdf:
  dpi: 300
```

## Lizenz

MIT
