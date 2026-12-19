from pathlib import Path
from bs4 import BeautifulSoup
from src.classification import classify

TEXT_EXTENSIONS = {".md", ".txt", ".rst", ".csv", ".json", ".yaml", ".yml", ".xml", ".html", ".htm", ".mmd", ".mermaid"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg"}

def ocr_image(path: Path):
    try:
        from PIL import Image
        import pytesseract
        # Si Tesseract no está en PATH, se omite OCR sin detener la ingesta.
        return pytesseract.image_to_string(Image.open(path), lang="spa+eng").strip()
    except Exception as exc:
        print(f"[OCR no disponible] {path.name}: {exc}")
        return ""

def load_documents(folder: Path):
    docs = []
    ignored = {".git", "node_modules", "__pycache__"}
    for path in folder.rglob("*"):
        if not path.is_file() or any(x in ignored for x in path.parts):
            continue
        ext = path.suffix.lower()
        text = ""
        if ext in TEXT_EXTENSIONS:
            text = path.read_text(encoding="utf-8", errors="ignore")
            if ext in {".html", ".htm"}:
                text = BeautifulSoup(text, "html.parser").get_text("\n")
        elif ext in IMAGE_EXTENSIONS:
            text = ocr_image(path)
            # La imagen se registra incluso si OCR no pudo extraer texto.
            if not text:
                text = f"Diagrama gráfico. Nombre del archivo: {path.name}. OCR sin texto extraíble."
        if text.strip():
            meta = classify(path)
            docs.append({"text": text.strip(), "source": str(path.relative_to(folder)), **meta})
    return docs
